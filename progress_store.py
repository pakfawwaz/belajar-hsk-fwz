"""Penyimpanan progress belajar di Postgres (opsional).

Identitas pengguna = "kode sinkron" acak (80 bit) yang dibuat browser. Server hanya menyimpan
hash SHA-256 dari kode itu, tidak pernah kodenya. Data disimpan per "sesi latihan":

    {"id": "k3j9...", "ts": 1764500000000, "k": "v"|"t", "m": "h2a", "it": [["我|wǒ", 100], ...]}

Sinkronisasi bersifat gabung (union): sesi yang sama dari dua perangkat digabung, dan versi
dengan item lebih banyak menang. Jadi HP dan laptop tidak saling menimpa.

Tabel memakai awalan hsk_ supaya tidak bentrok dengan tabel aplikasi lain di database yang sama.
"""

import hashlib
import json
import os
import re
import time

try:
    import psycopg
except ImportError:  # dependensi opsional: tanpa psycopg, fitur sinkron dimatikan
    psycopg = None

DB_URL = (os.environ.get("HSK_DB_URL") or os.environ.get("DATABASE_URL") or "").strip()

CODE_RE = re.compile(r"^HSK(-[A-Z2-9]{4}){4}$")
ID_RE = re.compile(r"^[a-z0-9]{8,24}$")
MODES = {"h2a", "a2h", "h2p", "p2h", "tr", "mock", "bab"}

MAX_PUSH = 50            # sesi baru per permintaan
MAX_ITEMS = 400          # item per sesi
MAX_SESSIONS_USER = 5000  # sesi per kode
MAX_TABLE_BYTES = 150 * 1024 * 1024  # pengaman: DB dipakai bersama aplikasi lain


class SyncError(Exception):
    """Kesalahan input yang aman ditampilkan ke pengguna."""


def enabled():
    return bool(psycopg and DB_URL)


def _connect():
    url = DB_URL
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    kw = {} if ("127.0.0.1" in url or "localhost" in url) else {"sslmode": "require"}
    return psycopg.connect(url, connect_timeout=10, **kw)


def init_db():
    with _connect() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS hsk_sessions (
                user_hash  TEXT        NOT NULL,
                id         TEXT        NOT NULL,
                ts         BIGINT      NOT NULL,
                n_items    INTEGER     NOT NULL,
                data       JSONB       NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                PRIMARY KEY (user_hash, id)
            )""")


def _user_hash(code):
    if not isinstance(code, str) or not CODE_RE.match(code):
        raise SyncError("Kode sinkron tidak valid.")
    return hashlib.sha256(code.encode()).hexdigest()


def _clean_session(s):
    """Validasi ketat; kembalikan sesi bersih atau None jika tidak valid."""
    if not isinstance(s, dict):
        return None
    sid, ts, k, m, it = s.get("id"), s.get("ts"), s.get("k"), s.get("m"), s.get("it")
    if not (isinstance(sid, str) and ID_RE.match(sid)):
        return None
    if not (isinstance(ts, (int, float)) and 1.6e12 < ts < 4.1e12):
        return None
    if k not in ("v", "t", "x") or m not in MODES or not isinstance(it, list) or not it:
        return None
    items = []
    for x in it[:MAX_ITEMS]:
        if (isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and 0 < len(x[0]) <= 80
                and isinstance(x[1], (int, float)) and 0 <= x[1] <= 100):
            items.append([x[0], int(x[1])])
    if not items:
        return None
    return {"id": sid, "ts": int(ts), "k": k, "m": m, "it": items}


def sync(code, have, push):
    """have: {id: jumlah_item} milik klien. push: daftar sesi baru/berubah dari klien.
    Mengembalikan sesi yang belum dimiliki klien (atau versi lebih lengkap)."""
    uh = _user_hash(code)
    if not isinstance(have, dict) or not isinstance(push, list):
        raise SyncError("Format permintaan tidak valid.")
    if len(push) > MAX_PUSH:
        raise SyncError("Terlalu banyak sesi dalam satu permintaan.")
    clean = [s for s in (_clean_session(x) for x in push) if s]

    with _connect() as c:
        if clean:
            size = c.execute("SELECT pg_total_relation_size('hsk_sessions')").fetchone()[0]
            count = c.execute("SELECT count(*) FROM hsk_sessions WHERE user_hash = %s", (uh,)).fetchone()[0]
            if size > MAX_TABLE_BYTES or count + len(clean) > MAX_SESSIONS_USER:
                raise SyncError("Kapasitas penyimpanan penuh.")
            for s in clean:
                c.execute(
                    """INSERT INTO hsk_sessions (user_hash, id, ts, n_items, data)
                       VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT (user_hash, id) DO UPDATE
                         SET ts = EXCLUDED.ts, n_items = EXCLUDED.n_items,
                             data = EXCLUDED.data, updated_at = now()
                       WHERE hsk_sessions.n_items < EXCLUDED.n_items""",
                    (uh, s["id"], s["ts"], len(s["it"]), json.dumps(s, ensure_ascii=False)))
        rows = c.execute(
            "SELECT id, n_items, data FROM hsk_sessions WHERE user_hash = %s ORDER BY ts", (uh,)
        ).fetchall()

    pull = []
    for sid, n, data in rows:
        mine = have.get(sid)
        if not isinstance(mine, int) or mine < n:
            pull.append(data)
    return {"pull": pull, "total": len(rows)}


HASH_RE = re.compile(r"^[0-9a-f]{64}$")
PASS = {"v": 100, "t": 80, "x": 100}  # batas "benar" sama dengan halaman Progress
TZ_OFFSET_MS = 7 * 3600 * 1000       # tanggal dihitung dalam WIB (Asia/Jakarta, tanpa DST)


def summary(user_hash, days=120):
    """Ringkasan harian tanpa isi jawaban, untuk kalender beasiswa.
    user_hash = SHA-256 kode sinkron (bukan kodenya), ditampilkan di aplikasi sebagai "ID ringkasan"."""
    if not isinstance(user_hash, str) or not HASH_RE.match(user_hash):
        raise SyncError("ID ringkasan tidak valid.")
    since = int((time.time() - days * 86400) * 1000)
    with _connect() as c:
        rows = c.execute(
            "SELECT data FROM hsk_sessions WHERE user_hash = %s AND ts >= %s ORDER BY ts", (user_hash, since)
        ).fetchall()
        total, last_ts = c.execute(
            "SELECT count(*), max(ts) FROM hsk_sessions WHERE user_hash = %s", (user_hash,)
        ).fetchone()

    per_day, mocks = {}, []
    for (s,) in rows:
        it = s.get("it") or []
        if not it:
            continue
        day = time.strftime("%Y-%m-%d", time.gmtime((s["ts"] + TZ_OFFSET_MS) / 1000))
        d = per_day.setdefault(day, {"d": day, "sessions": 0, "answers": 0, "ok": 0, "v": 0, "t": 0, "x": 0})
        d["sessions"] += 1
        d["answers"] += len(it)
        d["ok"] += sum(1 for _, score in it if score >= PASS.get(s.get("k"), 100))
        if s.get("k") in ("v", "t", "x"):
            d[s["k"]] += len(it)
        if s.get("m") == "mock":
            avg = sum(score for _, score in it) / len(it)
            mocks.append({"d": day, "n": len(it), "score": round(avg * 2)})  # skala /200, sama dengan Riwayat
    return {
        "tz": "Asia/Jakarta",
        "days": sorted(per_day.values(), key=lambda d: d["d"]),
        "mocks": mocks[-10:],
        "total_sessions": total,
        "last_ts": last_ts,
    }


def reset(code):
    uh = _user_hash(code)
    with _connect() as c:
        n = c.execute("DELETE FROM hsk_sessions WHERE user_hash = %s", (uh,)).rowcount
    return {"deleted": n}

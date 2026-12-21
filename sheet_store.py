"""Staging log belajar dari Google Sheet ke Postgres.

Server mengambil tab log sebagai CSV (lihat server.sheet_log). Setiap kali isinya berubah:

- hsk_sheet_snapshots  menyimpan CSV utuh (riwayat; hanya versi yang berbeda, maks. MAX_SNAPSHOTS)
- hsk_sheet_log        dibangun ulang dari snapshot terbaru: satu baris per baris Sheet yang berisi,
                       dengan tanggal yang sudah diisi (baris tanpa tanggal ikut tanggal di atasnya)

Contoh query:
    SELECT tanggal, count(*) FILTER (WHERE selesai) AS selesai
    FROM hsk_sheet_log GROUP BY tanggal ORDER BY tanggal DESC;
"""

import csv
import datetime as dt
import hashlib
import io
import re

import progress_store

MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_SNAPSHOTS = 500
DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{1,4})")

# nama kolom di Sheet (Indonesia atau Inggris) -> kolom tabel
COLUMNS = {
    "tanggal_raw": re.compile(r"^(tanggal|date)$", re.I),
    "bab": re.compile(r"^bab$", re.I),
    "aktivitas": re.compile(r"^(aktivitas|activity)$", re.I),
    "selesai": re.compile(r"^check\s*list$", re.I),
    "remark": re.compile(r"^remark$", re.I),
    "hanzi_baru": re.compile(r"^(list hanzi baru|new hanzi list)$", re.I),
    "kosakata": re.compile(r"^(kosa\s*kata|vocabulary)$", re.I),
    "grammar": re.compile(r"^grammar$", re.I),
}
TEXT_COLS = ["tanggal_raw", "bab", "aktivitas", "remark", "hanzi_baru", "kosakata", "grammar"]


def init_db():
    with progress_store._connect() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS hsk_sheet_snapshots (
                id         BIGSERIAL   PRIMARY KEY,
                fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                sha256     TEXT        NOT NULL UNIQUE,
                n_rows     INTEGER     NOT NULL,
                csv        TEXT        NOT NULL
            )""")
        c.execute("""
            CREATE TABLE IF NOT EXISTS hsk_sheet_log (
                row_no      INTEGER PRIMARY KEY,
                tanggal     DATE,
                tanggal_raw TEXT    NOT NULL DEFAULT '',
                bab         TEXT    NOT NULL DEFAULT '',
                aktivitas   TEXT    NOT NULL DEFAULT '',
                selesai     BOOLEAN NOT NULL DEFAULT false,
                remark      TEXT    NOT NULL DEFAULT '',
                hanzi_baru  TEXT    NOT NULL DEFAULT '',
                kosakata    TEXT    NOT NULL DEFAULT '',
                grammar     TEXT    NOT NULL DEFAULT '',
                snapshot_id BIGINT  NOT NULL
            )""")


def parse_rows(text):
    """CSV -> daftar dict siap simpan. Sama dengan pengurai di kalender: baris tanpa tanggal
    (atau "Pagi"/"Malam") ikut tanggal di atasnya; tahun salah ketik (< 2000) memakai tahun sebelumnya."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    header = [h.strip() for h in rows[0]]
    idx = {}
    for name, rx in COLUMNS.items():
        idx[name] = next((i for i, h in enumerate(header) if rx.match(h)), -1)
    if idx["tanggal_raw"] < 0 or idx["aktivitas"] < 0:
        raise ValueError("Kolom Tanggal/Aktivitas tidak ditemukan")

    out, cur, last_year = [], None, dt.date.today().year
    for n, r in enumerate(rows[1:], start=1):
        val = {k: (r[i].strip() if 0 <= i < len(r) else "") for k, i in idx.items()}
        m = DATE_RE.match(val["tanggal_raw"])
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if y < 2000:
                y = last_year
            try:
                cur = dt.date(y, mo, d)
                last_year = y
            except ValueError:
                pass  # tanggal mustahil: tetap pakai tanggal sebelumnya
        if not any(val[k] for k in TEXT_COLS):
            continue  # baris kosong (hanya kotak centang FALSE)
        row = {k: val[k] for k in TEXT_COLS}
        row.update(row_no=n, tanggal=cur, selesai=val["selesai"].upper() == "TRUE")
        out.append(row)
    return out


def store(text):
    """Simpan CSV bila berbeda dari snapshot terbaru, lalu bangun ulang hsk_sheet_log.
    Mengembalikan True bila ada perubahan."""
    raw = text.encode("utf-8")
    if len(raw) > MAX_CSV_BYTES:
        raise ValueError("CSV log terlalu besar")
    sha = hashlib.sha256(raw).hexdigest()
    with progress_store._connect() as c:
        last = c.execute("SELECT sha256 FROM hsk_sheet_snapshots ORDER BY fetched_at DESC, id DESC LIMIT 1").fetchone()
        if last and last[0] == sha:
            return False
        rows = parse_rows(text)
        snap_id = c.execute(
            """INSERT INTO hsk_sheet_snapshots (sha256, n_rows, csv) VALUES (%s, %s, %s)
               ON CONFLICT (sha256) DO UPDATE SET fetched_at = now()
               RETURNING id""",
            (sha, len(rows), text),
        ).fetchone()[0]
        c.execute("DELETE FROM hsk_sheet_log")
        with c.cursor() as cur:
            cur.executemany(
                """INSERT INTO hsk_sheet_log (row_no, tanggal, tanggal_raw, bab, aktivitas, selesai,
                                              remark, hanzi_baru, kosakata, grammar, snapshot_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                [(r["row_no"], r["tanggal"], r["tanggal_raw"], r["bab"], r["aktivitas"], r["selesai"],
                  r["remark"], r["hanzi_baru"], r["kosakata"], r["grammar"], snap_id) for r in rows],
            )
        c.execute(
            """DELETE FROM hsk_sheet_snapshots WHERE id NOT IN (
                   SELECT id FROM hsk_sheet_snapshots ORDER BY fetched_at DESC, id DESC LIMIT %s)""",
            (MAX_SNAPSHOTS,),
        )
    return True


def latest():
    """(epoch detik, csv) dari snapshot terbaru, atau None."""
    with progress_store._connect() as c:
        row = c.execute(
            "SELECT extract(epoch FROM fetched_at), csv FROM hsk_sheet_snapshots "
            "ORDER BY fetched_at DESC, id DESC LIMIT 1"
        ).fetchone()
    return (float(row[0]), row[1]) if row else None

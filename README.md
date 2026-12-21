# Belajar HSK 1

Latihan kosakata dan percakapan dari buku **新HSK教程 1 (New HSK Course 1)**.

- **Kosakata**: flashcard pilihan ganda untuk ±300 kata (汉字 ↔ arti, 汉字 ↔ pinyin), bisa dipilih per pelajaran.
- **Terjemahan**: 192 kalimat dari 45 percakapan (课文). Anda mengetik terjemahan bahasa Indonesia, lalu AI menilainya berdasarkan **makna**. Gaya peranakan/santai boleh dipakai.
- **Ujian**: mock test HSK 1 acak (40 soal: menyimak 20 + membaca 20, skor /200, lulus ≥ 120) atau latihan 模拟测练 per bab (20 soal). Bank soal 280 butir dari workbook bab 4–15 + 模拟试卷. Audio menyimak berupa MP3 (`public/audio/`, dibuat sekali dengan OpenAI TTS dari transkrip; suara pria/wanita sesuai naskah); gambar diganti emoji.
- **Progress**: kata & kalimat yang dikuasai, aktivitas 30 hari, hari beruntun, penguasaan per pelajaran, soal ujian yang sudah tercover per bab (dari mock test & latihan bab), daftar kata/kalimat lemah (bisa langsung dilatih), dan riwayat. Disinkronkan antar perangkat lewat *kode sinkron*.

## Pakai di HP

Tampilan HP memakai navigasi bawah (terjangkau jempol), tombol besar, dan layar tidak mati selama latihan.
Pasang sebagai aplikasi: buka situsnya di Chrome/Samsung Internet → menu ⋮ → **Tambahkan ke layar utama / Instal aplikasi**.
Kosakata dan Ujian tetap jalan saat sinyal hilang; audio yang pernah diputar tersimpan di HP (penilaian AI dan sinkron butuh internet). Semua tombol 🔊 memakai MP3, jadi tidak bergantung pada suara bawaan HP.

## Menjalankan secara lokal

```bash
pip install -r requirements.txt
AI_KEY=sk-... HSK_DB_URL=postgresql://... python server.py      # buka http://localhost:8000
```

Tanpa `AI_KEY` Anda menilai terjemahan sendiri. Tanpa `HSK_DB_URL` progress hanya tersimpan di browser (tetap bisa dipindah lewat backup/restore file).

## Deploy ke Heroku

`Procfile` → `python server.py`. Satu dependensi: `psycopg` (driver Postgres).

Sambungkan Postgres yang sudah ada (kredensial ikut diperbarui otomatis saat dirotasi):

```bash
heroku addons:attach postgresql-symmetrical-00660 -a hsk-fwz --as HSK_DB
```

Config vars:

| Nama | Wajib | Keterangan |
|---|---|---|
| `AI_KEY` | ya | API key OpenAI. Hanya dipakai di server, tidak pernah dikirim ke browser. |
| `HSK_DB_URL` | tidak | Diisi otomatis oleh `addons:attach --as HSK_DB`. Fallback: `DATABASE_URL`. |
| `AI_MODEL` | tidak | Default `gpt-4o-mini` |
| `RATE_LIMIT` | tidak | Maks. penilaian per IP per jam, default `200` |

| `SUMMARY_TOKEN` | tidak | Token rahasia untuk `GET /api/summary`. Nilai yang sama dipasang di kalender beasiswa sebagai `HSK_APP_TOKEN`. |
| `SUMMARY_USER_HASH` | tidak | "ID ringkasan" dari tab Progress → Sinkron (SHA-256 kode sinkron, bukan kodenya). |

### Ringkasan untuk kalender beasiswa

`GET /api/summary` dengan header `Authorization: Bearer <SUMMARY_TOKEN>` mengembalikan ringkasan harian 120 hari terakhir (WIB) untuk satu pengguna (`SUMMARY_USER_HASH`): jumlah sesi, jawaban, jawaban benar, per jenis (kosakata/kalimat/ujian), dan skor mock test. Isi jawaban tidak ikut dikirim. Tanpa kedua config var, rute ini menjawab 503.

```bash
heroku config:set -a hsk-fwz SUMMARY_TOKEN=<token-acak> SUMMARY_USER_HASH=<ID ringkasan>
```

Tombol **Ganti kode** di tab Progress membuat kode sinkron baru, memindahkan semua progress ke sana, dan menghapus data kode lama dari server. ID ringkasan ikut berubah, jadi perbarui `SUMMARY_USER_HASH` setelahnya.

Data progress disimpan di tabel `hsk_sessions` (dibuat otomatis). Server hanya menyimpan **hash** dari kode sinkron.

## Struktur

- `public/index.html` — seluruh aplikasi (data kosakata & percakapan ada di dalamnya)
- `server.py` — menyajikan `public/`, `POST /api/grade` (proxy ke OpenAI), `POST /api/sync` & `/api/sync/reset`, `GET /api/summary`
- `progress_store.py` — penyimpanan progress di Postgres

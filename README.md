# Belajar Mandarin

Aplikasi pribadi untuk belajar HSK dan merencanakan S2 berbeasiswa. Halaman:

- `/` — **Beranda**: pilih flashcard HSK atau kalender.
- `/hsk1/` — **Flashcard HSK 1** (HSK 2, 3, dst. menyusul di `/hsk2/`, `/hsk3/`).
- `/kalender/` — **Kalender Beasiswa S2**: tenggat beasiswa di Tiongkok, Hong Kong, Taiwan, jadwal tes Mandarin, dan bagian *Progres Mandarin*.

## Flashcard HSK 1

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
| `SUMMARY_USER_HASH` | tidak | "ID ringkasan" dari tab Progress → Sinkron (SHA-256 kode sinkron, bukan kodenya). Mengaktifkan data latihan di kalender. |
| `kode_hsk` | tidak | Alternatif `SUMMARY_USER_HASH`: kode sinkron Anda; server menghitung hash-nya sendiri. Perbarui bila memakai **Ganti kode**. |
| `LOG_SHEET_ID` | tidak | ID Google Sheet log belajar (dibagikan "siapa saja yang punya link"). Mengaktifkan log Sheet di kalender. |
| `LOG_SHEET_TAB` | tidak | Nama tab log, default `HSK Update` |
| `SHEET_WEBAPP_URL` | tidak | URL Web app Apps Script (`tools/sheet_webapp.gs`, berakhiran `/exec`). Mengaktifkan halaman **Catat belajar**. |
| `SHEET_WEBAPP_SECRET` | tidak | String acak panjang, sama dengan Script Property `SECRET` di Apps Script itu |

### Kalender & progres belajar

Sumber kalender ada di `kalender/` (`data/events.json` = semua tanggal, `template.html` = halaman). Setelah mengubahnya:

```bash
python kalender/build.py   # menulis public/kalender/index.html, public/kalender/kalender-beasiswa-s2.ics, kalender/dist/kalender-standalone.html
```

Bagian *Progres Mandarin* di kalender memakai dua sumber, keduanya opsional:

- `GET /api/log` — tab log belajar di Google Sheet sebagai CSV (cache 10 menit). Butuh `LOG_SHEET_ID`. Bila database aktif, setiap versi yang berubah di-staging ke Postgres (lihat di bawah); bila Google gagal, dipakai snapshot terakhir dari database.
- `GET /api/applog` — ringkasan harian latihan di aplikasi ini, 120 hari terakhir (WIB): jumlah sesi, jawaban, jawaban benar, dan skor mock test. Isi jawaban tidak ikut dikirim. Butuh `SUMMARY_USER_HASH` dan database.

Kedua rute bisa dibaca siapa pun yang membuka situs, sama seperti halaman kalendernya.

Tabel staging log Sheet (dibuat otomatis, `sheet_store.py`):

- `hsk_sheet_snapshots` — CSV utuh setiap kali isinya berubah (riwayat, maks. 500 versi).
- `hsk_sheet_log` — baris dari snapshot terbaru: `tanggal` (sudah diisi untuk baris tanpa tanggal), `bab`, `aktivitas`, `selesai`, `remark`, `hanzi_baru`, `kosakata`, `grammar`.

```sql
SELECT tanggal, count(*) FILTER (WHERE selesai) AS selesai
FROM hsk_sheet_log GROUP BY tanggal ORDER BY tanggal DESC;
```

```bash
heroku config:set -a hsk-fwz LOG_SHEET_ID=<id-sheet> SUMMARY_USER_HASH=<ID ringkasan>
```

Tombol **Ganti kode** di tab Progress membuat kode sinkron baru, memindahkan semua progress ke sana, dan menghapus data kode lama dari server. ID ringkasan ikut berubah, jadi perbarui `SUMMARY_USER_HASH` (atau `kode_hsk`) setelahnya.

Data progress disimpan di tabel `hsk_sessions` (dibuat otomatis). Server hanya menyimpan **hash** dari kode sinkron.

### Catat belajar (`/catat/`)

Form untuk menambah baris log (aktivitas, tanggal, sudah dikerjakan / rencana, detail opsional) dan mencentang rencana yang sudah dikerjakan. Penulisan lewat `POST /api/log/add` → Apps Script yang terpasang di Sheet; server tidak butuh kredensial Google.

Hanya pemilik yang bisa menulis: permintaan harus membawa kode sinkron dari perangkat itu (diambil dari aplikasi HSK 1), dan hash-nya harus sama dengan `SUMMARY_USER_HASH` / `kode_hsk`. Jadi buka HSK 1 → Progress → Sinkron dengan kode Anda di setiap perangkat yang dipakai untuk mencatat.

Pasang sekali:

1. Buka Sheet log → **Ekstensi → Apps Script**. Ganti isi `Code.gs` dengan `tools/sheet_webapp.gs`, simpan.
2. **Project Settings → Script Properties → Add script property**: `SECRET` = string acak panjang.
3. **Deploy → New deployment → Web app**, *Execute as: Me*, *Who has access: Anyone*. Izinkan akses, salin URL `/exec`.
4. Config var Heroku: `SHEET_WEBAPP_URL` = URL tadi, `SHEET_WEBAPP_SECRET` = string yang sama dengan `SECRET`.

Setelah mengubah `sheet_webapp.gs`: **Deploy → Manage deployments → Edit → Version: New version** (URL tetap).

## Struktur

- `public/index.html` — Beranda
- `public/hsk1/index.html` — seluruh aplikasi HSK 1 (data kosakata & percakapan ada di dalamnya)
- `public/catat/index.html` — form catat belajar (menulis ke Google Sheet)
- `public/kalender/` — hasil build kalender (jangan diedit langsung)
- `kalender/` — sumber kalender: `data/events.json`, `template.html`, `build.py`
- `server.py` — menyajikan `public/` (CSP per halaman), `POST /api/grade` (proxy ke OpenAI), `POST /api/sync` & `/api/sync/reset`, `GET /api/log`, `GET /api/applog`, `POST /api/log/add`
- `progress_store.py` — penyimpanan progress di Postgres
- `sheet_store.py` — staging log Google Sheet ke Postgres
- `tools/sheet_webapp.gs` — Apps Script penerima log, dipasang di Google Sheet

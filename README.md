# Belajar HSK 1

Latihan kosakata dan percakapan dari buku **新HSK教程 1 (New HSK Course 1)**.

- **Kosakata**: flashcard pilihan ganda untuk ±300 kata (汉字 ↔ arti, 汉字 ↔ pinyin), bisa dipilih per pelajaran.
- **Terjemahan Kalimat**: 192 kalimat dari 45 percakapan (课文). Anda mengetik terjemahan bahasa Indonesia, lalu AI menilainya berdasarkan **makna**. Gaya peranakan/santai boleh dipakai.

## Menjalankan secara lokal

```bash
AI_KEY=sk-... python server.py      # buka http://localhost:8000
```

Tanpa `AI_KEY`, aplikasi tetap jalan. Anda menilai terjemahan sendiri dengan melihat terjemahan acuan.

## Deploy ke Heroku

Aplikasinya memakai Python standar tanpa dependensi (`Procfile` → `python server.py`).

Config vars:

| Nama | Wajib | Keterangan |
|---|---|---|
| `AI_KEY` | ya | API key OpenAI. Hanya dipakai di server, tidak pernah dikirim ke browser. |
| `AI_MODEL` | tidak | Default `gpt-4o-mini` |
| `RATE_LIMIT` | tidak | Maks. penilaian per IP per jam, default `200` |

## Struktur

- `public/index.html` — seluruh aplikasi (data kosakata & percakapan ada di dalamnya)
- `server.py` — menyajikan `public/` dan endpoint `POST /api/grade` (proxy ke OpenAI)

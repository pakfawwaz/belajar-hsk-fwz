/**
 * Penerima log belajar dari aplikasi Belajar Mandarin (halaman /catat/).
 *
 * Pasang sekali:
 * 1. Buka Google Sheet log → Ekstensi → Apps Script. Hapus isi Code.gs, tempel file ini, Simpan.
 * 2. Project Settings (ikon gerigi) → Script Properties → Add script property:
 *      SECRET = string acak panjang (sama persis dengan config var SHEET_WEBAPP_SECRET di Heroku)
 * 3. Deploy → New deployment → Select type: Web app
 *      Execute as: Me   ·   Who has access: Anyone
 *    Izinkan akses saat diminta, lalu salin "Web app URL" (berakhiran /exec)
 *    ke config var SHEET_WEBAPP_URL di Heroku.
 * Setelah mengubah file ini: Deploy → Manage deployments → Edit (pensil) → Version: New version → Deploy.
 *
 * Tanpa SECRET yang cocok, permintaan ditolak. Kolom: Tanggal, Bab, Aktivitas, CheckList, Remark,
 * List Hanzi Baru, Kosa kata, Grammar.
 *
 * Permintaan (JSON, POST):
 *   { secret, tab, rows: [{tanggal:"dd/mm/yyyy", bab, aktivitas, selesai, remark, hanzi, kosakata, grammar}] }
 *     -> tambah baris setelah baris terakhir yang berisi tanggal/bab/aktivitas
 *   { secret, tab, check: {tanggal:"dd/mm/yyyy", aktivitas} }
 *     -> centang rencana pertama yang cocok dan belum dicentang
 */
const COLS = 8;
const MAX_ROWS = 10;
const DATE_RE = /^(\d{1,2})\/(\d{1,2})\/(\d{2,4})$/;

function doPost(e) {
  let d;
  try {
    d = JSON.parse(e.postData.contents);
  } catch (err) {
    return reply({ ok: false, error: 'bad json' });
  }
  const secret = PropertiesService.getScriptProperties().getProperty('SECRET');
  if (!secret || d.secret !== secret) return reply({ ok: false, error: 'secret' });
  const sh = SpreadsheetApp.getActive().getSheetByName(d.tab || 'HSK Update');
  if (!sh) return reply({ ok: false, error: 'tab' });

  const lock = LockService.getDocumentLock();
  lock.waitLock(10000);
  try {
    if (d.check) return reply(check(sh, d.check));
    return reply(append(sh, Array.isArray(d.rows) ? d.rows.slice(0, MAX_ROWS) : []));
  } finally {
    lock.releaseLock();
  }
}

function append(sh, rows) {
  if (!rows.length) return { ok: false, error: 'rows' };
  const last = lastFilledRow(sh);
  const start = last + 1;
  // Ikuti tipe kolom Tanggal yang sudah ada (tanggal asli atau teks), supaya ekspor CSV
  // (gviz) tidak mengosongkan sel bertipe campuran.
  const ref = lastDateCell(sh, last);
  const asDate = ref && ref.getValue() instanceof Date;
  const values = rows.map((r) => [
    asDate ? toDate(r.tanggal) : safe(r.tanggal),
    safe(r.bab), safe(r.aktivitas), r.selesai === true,
    safe(r.remark), safe(r.hanzi), safe(r.kosakata), safe(r.grammar),
  ]);
  const dateRange = sh.getRange(start, 1, values.length, 1);
  if (asDate) dateRange.setNumberFormat(ref.getNumberFormat());
  else dateRange.setNumberFormat('@');
  sh.getRange(start, 4, values.length, 1).insertCheckboxes();
  sh.getRange(start, 1, values.length, COLS).setValues(values);
  return { ok: true, row: start, added: values.length };
}

// Centang rencana yang sudah dikerjakan: baris pertama dengan tanggal (baris tanpa tanggal ikut
// tanggal di atasnya) dan aktivitas yang sama, yang CheckList-nya belum dicentang.
function check(sh, c) {
  const n = sh.getLastRow();
  if (n < 2) return { ok: false, error: 'notfound' };
  const shown = sh.getRange(1, 1, n, 3).getDisplayValues();
  const done = sh.getRange(1, 4, n, 1).getValues();
  const wantDate = normDate(c.tanggal);
  const want = String(c.aktivitas || '').trim().toLowerCase();
  if (!wantDate || !want) return { ok: false, error: 'check' };
  let date = '';
  for (let i = 1; i < n; i++) {
    const a = normDate(shown[i][0]);
    if (a) date = a;
    if (date === wantDate && shown[i][2].trim().toLowerCase() === want && done[i][0] !== true) {
      sh.getRange(i + 1, 4).setValue(true);
      return { ok: true, row: i + 1 };
    }
  }
  return { ok: false, error: 'notfound' };
}

// Baris terakhir yang berisi Tanggal, Bab, atau Aktivitas (kotak centang kosong tidak dihitung).
function lastFilledRow(sh) {
  const n = sh.getLastRow();
  if (n < 2) return 1;
  const v = sh.getRange(1, 1, n, 3).getDisplayValues();
  for (let i = n - 1; i >= 0; i--) {
    if (v[i].some((x) => String(x).trim() !== '')) return i + 1;
  }
  return 1;
}

function lastDateCell(sh, last) {
  if (last < 2) return null;
  const v = sh.getRange(2, 1, last - 1, 1).getDisplayValues();
  for (let i = v.length - 1; i >= 0; i--) {
    if (DATE_RE.test(v[i][0].trim())) return sh.getRange(i + 2, 1);
  }
  return null;
}

// "1/2/2027" dan "01/02/2027" dianggap sama.
function normDate(s) {
  const m = DATE_RE.exec(String(s || '').trim());
  return m ? [+m[1], +m[2], +m[3]].join('/') : '';
}

function toDate(s) {
  const m = DATE_RE.exec(String(s || '').trim());
  return m ? new Date(+m[3], +m[2] - 1, +m[1]) : safe(s);
}

// Teks yang diawali = + - @ disimpan sebagai teks biasa, bukan rumus.
function safe(x) {
  const s = String(x == null ? '' : x);
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}

function reply(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

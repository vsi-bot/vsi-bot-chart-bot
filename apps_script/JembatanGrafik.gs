/**
 * Jembatan Grafik: chart-bot membaca data dari Google Drive lewat sini.
 * Hanya bisa membaca 4 sumber di bawah dan menulis ke folder "Grafik Riset". Tidak ada aksi lain.
 *
 * Pasang (akun pemilik Drive riset): script.google.com > New project > tempel file ini >
 *   jalankan siapkan() > beri izin > salin TOKEN dari Execution log >
 *   Deploy > New deployment > Web app, Execute as: Me, Who has access: Anyone.
 * URL Web app -> secret GRAFIK_URL. TOKEN -> secret GRAFIK_TOKEN.
 */
var GS_ = 'application/vnd.google-apps.spreadsheet';
var FOLDER_HASIL = 'Grafik Riset';
var JENIS_HASIL = { pdf: 'application/pdf', html: 'text/html', json: 'application/json' };

/** Jalankan SEKALI. Mencari sumber data menurut nama, membuat TOKEN dan folder hasil. Aman diulang. */
function siapkan() {
  var p = PropertiesService.getScriptProperties();
  p.setProperty('INDUSTRI', satu_(DriveApp.getFilesByName('Database Industri'), 'Database Industri', function (f) { return f.getMimeType() === GS_; }).getId());
  p.setProperty('MAKRO', satu_(DriveApp.getFilesByName('Economic Outlook Data'), 'Economic Outlook Data', function (f) { return f.getMimeType() === GS_; }).getId());
  p.setProperty('JISDOR', satu_(DriveApp.getFilesByName('jisdor.csv'), 'jisdor.csv').getId());
  var riwayat = satu_(DriveApp.getFoldersByName('data_riwayat'), 'data_riwayat');
  p.setProperty('RIWAYAT', riwayat.getId());
  p.setProperty('EMITEN', satu_(riwayat.getParents().next().getFoldersByName('data'), 'data').getId());
  if (!p.getProperty('HASIL')) p.setProperty('HASIL', DriveApp.createFolder(FOLDER_HASIL).getId());
  if (!p.getProperty('TOKEN')) p.setProperty('TOKEN', (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, ''));
  var n = ambil_({ nama: 'industri' }).data.length;                 // memancing izin unduh Sheet sekaligus menguji
  Logger.log('Semua sumber ditemukan (uji unduh: ' + Math.round(n * 0.75 / 1024) + ' KB)');
  Logger.log('Folder hasil: ' + DriveApp.getFolderById(p.getProperty('HASIL')).getUrl());
  Logger.log('TOKEN: ' + p.getProperty('TOKEN'));
}

function satu_(iter, nama, saring) {
  var hasil = [];
  while (iter.hasNext()) { var f = iter.next(); if (!f.isTrashed() && (!saring || saring(f))) hasil.push(f); }
  if (hasil.length !== 1) throw new Error('"' + nama + '" harus tepat satu di Drive, ditemukan ' + hasil.length);
  return hasil[0];
}

function doPost(e) {
  try {
    var d = JSON.parse(e.postData.contents), token = PropertiesService.getScriptProperties().getProperty('TOKEN');
    if (!token || d.token !== token) return jawab_({ ok: false, error: 'token' });
    if (d.aksi === 'ambil') return jawab_(ambil_(d));
    if (d.aksi === 'simpan') return jawab_(simpan_(d));
    return jawab_({ ok: false, error: 'aksi' });
  } catch (err) {
    return jawab_({ ok: false, error: String(err && err.message || err) });
  }
}

function jawab_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function b64_(blob) { return Utilities.base64Encode(blob.getBytes()); }

function ambil_(d) {
  var p = PropertiesService.getScriptProperties();
  if (d.nama === 'industri' || d.nama === 'makro') {
    var r = UrlFetchApp.fetch('https://docs.google.com/spreadsheets/d/' + p.getProperty(d.nama.toUpperCase()) + '/export?format=xlsx',
      { headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() }, muteHttpExceptions: true });
    if (r.getResponseCode() !== 200) return { ok: false, error: 'unduh ' + d.nama + ': HTTP ' + r.getResponseCode() };
    return { ok: true, data: b64_(r.getBlob()) };
  }
  if (d.nama === 'jisdor') return { ok: true, data: b64_(DriveApp.getFileById(p.getProperty('JISDOR')).getBlob()) };
  if (d.nama === 'emiten' || d.nama === 'riwayat') {
    if (!/^[A-Z]{4}$/.test(d.kode || '')) return { ok: false, error: 'kode' };
    var it = DriveApp.getFolderById(p.getProperty(d.nama.toUpperCase())).getFilesByName(d.kode + '.json'), baru = null;
    while (it.hasNext()) { var f = it.next(); if (!f.isTrashed() && (!baru || f.getLastUpdated() > baru.getLastUpdated())) baru = f; }
    return { ok: true, data: baru ? b64_(baru.getBlob()) : null };     // null = emiten belum punya data itu
  }
  return { ok: false, error: 'nama' };
}

/** Menyimpan hasil ke folder "Grafik Riset". Hasil lama dengan nama sama di folder itu dipindah ke sampah. */
function simpan_(d) {
  var m = /^[A-Za-z0-9 _-]{1,80}\.(pdf|html|json)$/.exec(d.nama || '');
  if (!m) return { ok: false, error: 'nama file' };
  var folder = DriveApp.getFolderById(PropertiesService.getScriptProperties().getProperty('HASIL')), kunci = LockService.getScriptLock();
  kunci.waitLock(60000);
  try {
    var lama = [], it = folder.getFilesByName(d.nama);
    while (it.hasNext()) lama.push(it.next());
    folder.createFile(Utilities.newBlob(Utilities.base64Decode(d.data), JENIS_HASIL[m[1]], d.nama));
    lama.forEach(function (f) { f.setTrashed(true); });
    return { ok: true };
  } finally {
    kunci.releaseLock();
  }
}

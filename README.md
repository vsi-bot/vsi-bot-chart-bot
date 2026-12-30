# vsi-bot-chart-bot

Mesin grafik bersama untuk bot riset Victoria Sekuritas. Data mentah masuk, keluar:

- **PDF** (utama): halaman Tinjauan Makro Ekonomi, Tinjauan Industri, dan Analisis Keuangan di template Equity Research
- **HTML interaktif**: satu file, bisa dibuka tanpa internet; ada keterangan saat disorot, rentang waktu, ganti jenis grafik, tabel, unduh PNG/CSV
- **SVG dan PNG** per grafik untuk disisipkan bot lain ke PDF, Word, atau Discord
- **`*_fakta.json`**: angka terbaru, setahun lalu, tertinggi, terendah per seri, sebagai bahan narasi dan pengecekan angka

## Pakai
```
pip install -r requirements.txt && python -m playwright install chromium
python bot.py resep resep/contoh.yaml       # grafik sesuai resep
python bot.py cepat data.xlsx               # file mentah CSV/Excel, tanpa resep
python bot.py cepat data.csv --jenis garis --mulai 2023-01
```
Data dibaca dari folder `data/` (atau variabel `CHART_DATA`): `industri.xlsx` (Database Industri), `makro.xlsx`
(Economic Outlook Data), `KODE.json` dan `KODE_riwayat.json` (data emiten), serta file lain yang disebut resep.
Repo ini publik: folder `data/` dan `hasil/` tidak ikut di-commit.

## Aturan yang disepakati
| Hal | Aturan |
|---|---|
| Rentang | Kuartalan sejak 1Q22, bulanan sejak Jan 2024, harian sejak Jan 2024, tahunan sejak 2022 (`AWAL` di `grafik/periode.py`; per grafik lewat `mulai:`) |
| Label angka | Hanya tertinggi, terendah, terbaru. Titik yang sama digabung; nilai kembar memakai kejadian terakhir. Peringkat, donat, dan waterfall memakai label di semua batang |
| Warna | Merah `#C00000`, lalu abu-abu dan merah muda (`T.seri` di `grafik/mesin.js`) |
| Dua satuan | Dua panel dengan sumbu waktu yang sama, bukan dua sumbu di satu bidang |
| Batang dua seri > 8 periode | Satu panel per seri supaya labelnya terbaca |
| Data kosong | Tetap kosong. Kuartal yang laporannya tidak ada diisi kolom pembanding tahun berikutnya, dengan catatan kaki |
| Harga tanggal berjalan | Tidak dipakai karena belum final |

## Resep
Satu entri = satu grafik. `jenis` boleh dikosongkan, bot memilih dari bentuk datanya. Contoh lengkap: `resep/contoh.yaml`.

- `sumber`: `industri` (kode = nama tab), `makro` (kode = `NEGARA|Event`), `emiten` (ticker + akun), `rasio`, `file`
- `jenis`: `garis`, `tangga`, `area`, `batang`, `tumpuk`, `peringkat`, `donat`; `bentuk`: `kategori`, `waterfall`, `sebar`
- `olah`: `yoy`, `berurutan` (MoM/QoQ), `ttm`, `isi_maju`, `skala: {bagi, satuan}`, `gabung: {ke, cara}`, `indeks: periode`
- `acuan`: garis batas, mis. PMI 50

Grafik yang datanya tidak layak ditahan beserta alasannya; grafik lain tetap dibuat.

## Isi
`grafik/data.py` pembaca data · `periode.py` · `olah.py` · `periksa.py` · `pilih.py` pemilih jenis · `resep.py` · `mesin.js` penggambar ·
`ui.js` interaksi · `keluar.py` PDF/HTML/SVG/PNG · `tes/`

## Data otomatis
Workflow **Buat Grafik** (19:47 WIB hari kerja, atau manual) mengambil data yang disebut resep dari Google Drive, lalu
menyimpan PDF, HTML, dan fakta angka ke folder Drive **Grafik Riset**. Pemasangan: `docs/pasang.md`.

## Dipakai idx-financial-bot
Laporan `/pdf` memakai salinan `grafik/mesin.js` di `assets/grafik/mesin.js` repo itu. Bila mesin ini diubah, salin ulang
filenya dan jalankan `python tests/test_grafik.py` di sana.

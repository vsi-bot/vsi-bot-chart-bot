# Menyambungkan chart-bot ke Google Drive (sekali saja, sekitar 10 menit)

Pakai akun Google **research.victoriasekuritas@gmail.com**, pemilik data.

1. Buka https://script.google.com, klik **New project**, beri nama `Jembatan Grafik`.
2. Hapus isi editor, tempel seluruh isi `apps_script/JembatanGrafik.gs`, lalu **Save**.
3. Pilih fungsi **siapkan** di atas editor, klik **Run**, dan beri izin. Bila muncul "Google hasn't verified this app":
   **Advanced > Go to Jembatan Grafik (unsafe) > Allow**. Aplikasi itu adalah skrip yang baru ditempel.
4. Di **Execution log** harus muncul "Semua sumber ditemukan". Salin nilai **TOKEN**.
5. **Deploy > New deployment > Web app**. Execute as: **Me**. Who has access: **Anyone**. Klik **Deploy**, salin **URL** yang berakhiran `/exec`.
6. Buka repo ini di GitHub: **Settings > Secrets and variables > Actions > New repository secret** (bukan Variables):
   - `GRAFIK_URL` = URL dari langkah 5
   - `GRAFIK_TOKEN` = TOKEN dari langkah 4
7. Tab **Actions > Buat Grafik > Run workflow**. Hasilnya muncul di Drive, folder **Grafik Riset**.

Jangan menaruh URL atau TOKEN di file repo, issue, atau chat.

**Bila skrip diperbarui:** Deploy > Manage deployments > ikon pensil > Version: New version > Deploy. URL tetap sama.

**Bila TOKEN bocor:** Project Settings > Script Properties, hapus `TOKEN`, jalankan `siapkan` lagi, lalu perbarui secret.

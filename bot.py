"""chart-bot.

  python bot.py resep resep/contoh.yaml            # resep -> PDF + HTML interaktif + SVG/PNG
  python bot.py resep resep/contoh.yaml --drive    # ambil data dari Drive, simpan hasil ke folder "Grafik Riset"
  python bot.py cepat data.xlsx [--jenis garis]    # file mentah -> grafik, tanpa resep
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from grafik import ambil, data, keluar, resep


def tanggal(bhs):
    h = dt.datetime.now(dt.timezone(dt.timedelta(hours=7)))
    id_ = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
    return f"{h.day} {id_[h.month - 1]} {h.year}" if bhs == "id" else f"{h:%B} {h.day}, {h.year}"


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="mode", required=True)
    r = s.add_parser("resep")
    r.add_argument("file")
    r.add_argument("--drive", action="store_true", help="ambil data dari Google Drive dan simpan hasilnya ke sana")
    c = s.add_parser("cepat")
    c.add_argument("file")
    c.add_argument("--sheet")
    c.add_argument("--judul")
    c.add_argument("--mulai", help="awal rentang, mis. 2023-01 atau 2022-Q1")
    c.add_argument("--jenis", choices=["garis", "tangga", "area", "batang", "tumpuk", "peringkat", "donat"])
    for x in (r, c):
        x.add_argument("--hasil", default="hasil")
        x.add_argument("--tanpa-gambar", action="store_true", help="lewati SVG/PNG per grafik")
    o = a.parse_args(argv)
    if o.mode == "resep":
        if o.drive:
            if not ambil.siap():
                sys.exit("Secret GRAFIK_URL / GRAFIK_TOKEN belum diisi (lihat docs/pasang.md)")
            gagal = ambil.unduh(resep.buka(o.file), data.FOLDER)
            for g in gagal:
                print(f"  GAGAL AMBIL {g}")
        isi = resep.semua(o.file)
    else:
        try:
            g = resep.cepat(o.file, o.sheet, o.judul, o.jenis, mulai=o.mulai)
        except (resep.Ditahan, ValueError, KeyError) as e:
            sys.exit(f"Grafik tidak dibuat: {e}")
        isi = {"judul": o.judul or Path(o.file).stem.replace("_", " "), "bahasa": "id", "bagian": [{"judul": "Grafik", "grafik": g}], "ditahan": []}
    if o.mode == "resep" and o.drive and not any(b["grafik"] for b in isi["bagian"]):
        sys.exit("Tidak ada grafik yang bisa dibuat; hasil lama di Drive tidak diubah")
    ids = [g["id"] for b in isi["bagian"] for g in b["grafik"]]
    if len(ids) != len(set(ids)):
        sys.exit("Ada judul/id grafik yang kembar di resep")
    out = Path(o.hasil)
    out.mkdir(parents=True, exist_ok=True)
    nama = Path(o.file).stem
    lap = keluar.tulis_pdf(isi, out / f"{nama}.pdf", tanggal(isi["bahasa"])) if ids else []
    (out / f"{nama}.html").write_text(keluar.html_interaktif(isi), encoding="utf-8")
    if not o.tanpa_gambar and ids:
        keluar.tulis_gambar(isi, out / "gambar")
    # Fakta angka per grafik: bahan narasi (Claude Duet) dan pengecek angka.
    (out / f"{nama}_fakta.json").write_text(json.dumps([{"id": g["id"], "judul": g["judul"], "bagian": b["judul"], "fakta": g["fakta"], "sumber": g["sumber"], "temuan": g["temuan"]}
                                                       for b in isi["bagian"] for g in b["grafik"]], ensure_ascii=False, indent=1), encoding="utf-8")
    if o.mode == "resep" and o.drive:
        for f in (f"{nama}.pdf", f"{nama}.html", f"{nama}_fakta.json"):
            ambil.simpan(out / f)
        print("Hasil tersimpan di Drive, folder Grafik Riset")
    print(f"{len(ids)} grafik dibuat, {len(isi['ditahan'])} ditahan")
    for d in isi["ditahan"]:
        print(f"  DITAHAN {d['grafik']}: {d['alasan']}")
    for b in isi["bagian"]:
        for g in b["grafik"]:
            for t in g["temuan"]:
                print(f"  {t[0]} {g['judul']}: {t[1]}")
    for q in lap:
        if q["dibuang"] or q["meluap"]:
            print(f"  TATA LETAK {q['judul']}: {q['dibuang']} label tidak muat{', teks meluap' if q['meluap'] else ''}")
    if o.mode == "resep" and o.drive and gagal:
        sys.exit(1)                                        # hasil tetap tersimpan, tetapi run ditandai gagal agar terlihat
    return isi, lap


if __name__ == "__main__":
    main()

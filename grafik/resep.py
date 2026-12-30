"""Resep YAML -> spec grafik (JSON yang dibaca mesin.js)."""
import datetime as dt
import re
from pathlib import Path

import yaml

from . import data as D, olah as O, periksa, periode as P, pilih

BULAN = {"id": "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split(), "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()}


class Ditahan(Exception):
    """Grafik tidak dibuat karena datanya tidak layak."""


def ambil(r: dict, hari_ini=None) -> D.Seri:
    """Satu entri `seri:` di resep -> Seri yang sudah diolah."""
    src = r["sumber"]
    if src == "industri":
        s = D.industri(r["kode"], r.get("kolom", ""))
    elif src == "makro":
        s = D.makro(r["kode"])
    elif src == "emiten":
        s = D.emiten(r["ticker"], r["akun"])
    elif src == "rasio":
        s = O.rasio(ambil(r["pembilang"], hari_ini), ambil(r["penyebut"], hari_ini), r["nama"])
    elif src == "file":
        t = D.berkas(D.FOLDER / r["file"], [r["kolom"]] if r.get("kolom") else None, r.get("sheet"))
        s = t["seri"][0]
        s.catatan += t["catatan"]
    else:
        raise ValueError(f"sumber tidak dikenal: {src}")
    s = D.buang_hari_ini(s, hari_ini)
    for langkah in r.get("olah", []):
        nama, arg = (langkah, None) if isinstance(langkah, str) else next(iter(langkah.items()))
        if nama == "skala":
            s = O.skala(s, float(arg["bagi"]), arg["satuan"])
        elif nama == "gabung":
            s = O.gabung(s, arg["ke"], arg.get("cara", "rata"))
        elif nama == "indeks":
            s = O.indeks(s, str(arg))
        elif nama in ("yoy", "berurutan", "ttm", "isi_maju"):
            s = getattr(O, nama)(s)
        else:
            raise ValueError(f"olahan tidak dikenal: {nama}")
    for k in ("nama", "satuan"):
        if r.get(k):
            setattr(s, k, r[k])
    if r.get("label_sumber"):
        s.sumber = r["label_sumber"]
    return s


def label(k, f, bhs="id"):
    b = BULAN[bhs]
    return {"H": lambda: f"{int(k[8:])} {b[int(k[5:7]) - 1]} {k[:4]}", "M": lambda: f"{b[int(k[5:7]) - 1]} {k[:4]}",
            "K": lambda: f"{k[-1]}Q{k[2:4]}", "T": lambda: k}[f]()


def tulis(v, des, bhs="id", tanda=False):
    t = f"{v:{'+' if tanda else ''},.{des}f}"
    return t if bhs == "en" else t.translate(str.maketrans(",.", ".,"))


def bersatuan(v, des, satuan, bhs="id"):
    """154,0 + 'USD/ton' -> 'USD 154,0/ton'; 1,65 + 'USD miliar' -> 'USD 1,65 miliar'."""
    m = re.fullmatch(r"(USD|US\$|Rp|IDR|MYR|sen USD)(/| per | )(.+)", satuan or "")
    n = tulis(abs(v), des, bhs)
    minus = "-" if v < 0 and float(f"{abs(v):.{des}f}") else ""
    if m:
        ekor = "" if m[2] == " per " else m[2] + m[3]
        return f"{minus}{m[1]}{'' if m[1] == 'Rp' else ' '}{n}{ekor}"
    if satuan in ("", "indeks") or (satuan or "").startswith("indeks"):
        return minus + n
    return minus + n + ("%" if satuan == "%" else " " + satuan)


def desimal(nilai, satuan):
    m = max((abs(v) for v in nilai if v is not None), default=0)
    if satuan.startswith("%"):
        return 1 if all(v is None or abs(v * 10 - round(v * 10)) < 1e-6 for v in nilai) else 2
    return 0 if m >= 1000 else 1 if m >= 20 else 2


def bacaan(s: D.Seri, x: list, des: int, bhs="id") -> dict:
    """Fakta angka untuk narasi: terbaru, setahun lalu, tertinggi, terendah. Tanpa penafsiran sebab-akibat."""
    isi = {k: s.data[k] for k in x if s.data.get(k) is not None}
    akhir = max(isi)
    lalu = P.setahun_lalu(akhir, s.freq)
    if s.freq == "H":                                   # hari bursa terakhir pada/sebelum tanggal yang sama
        calon = [k for k in s.data if k <= lalu and (dt.date.fromisoformat(lalu) - dt.date.fromisoformat(k)).days <= 10]
        lalu = max(calon, default=None)
    a, b = isi[akhir], s.data.get(lalu) if lalu else None
    hi, lo = max(isi, key=lambda k: (isi[k], k)), min(isi, key=lambda k: (isi[k], [-ord(c) for c in k]))
    f = {"nama": s.nama, "satuan": s.satuan, "terbaru": [akhir, a], "setahun_lalu": [lalu, b] if b is not None else None,
         "tertinggi": [hi, isi[hi]], "terendah": [lo, isi[lo]]}
    n = lambda v: bersatuan(v, des, s.satuan, bhs)
    L = lambda k: label(k, s.freq, bhs)
    ubah = ""
    if b is not None:
        persen, poin = s.satuan == "%", s.satuan.startswith("indeks")
        d = a - b if persen or poin else (a / b - 1) * 100 if b > 0 and a > 0 else None
        if d is None:
            ubah = f", dibandingkan {n(b)} pada {L(lalu)}" if bhs == "id" else f", versus {n(b)} in {L(lalu)}"
        elif abs(d) < 0.005:
            ubah = f", sama dengan {L(lalu)}" if bhs == "id" else f", unchanged from {L(lalu)}"
        else:
            besar = tulis(abs(d), 2 if persen else des if poin else 1, bhs)
            ubah = (f", {'naik' if d > 0 else 'turun'} {besar}{' poin persen' if persen else ' poin' if poin else '%'} dari {n(b)} pada {L(lalu)}" if bhs == "id"
                    else f", {'up' if d > 0 else 'down'} {besar}{' ppt' if persen else ' pts' if poin else '%'} from {n(b)} in {L(lalu)}")
    if bhs == "id":
        teks = f"{s.nama} {n(a)} pada {L(akhir)}{ubah}. Tertinggi {n(isi[hi])} ({L(hi)}), terendah {n(isi[lo])} ({L(lo)})."
    else:
        teks = f"{s.nama} at {n(a)} in {L(akhir)}{ubah}. High {n(isi[hi])} ({L(hi)}), low {n(isi[lo])} ({L(lo)})."
    f["teks"] = teks
    return f


def rakit(g: dict, bhs="id", hari_ini=None) -> dict:
    """Satu grafik di resep -> spec."""
    if g.get("bentuk") in ("kategori", "waterfall"):
        return _kategori(g, bhs, hari_ini)
    seri = [ambil(r, hari_ini) for r in g["seri"]]
    freq = {s.freq for s in seri}
    if len(freq) > 1:
        ke = max(freq, key=P.FREQ.index)               # disamakan ke yang paling jarang
        seri = [O.gabung(s, ke, r.get("cara_gabung", "jumlah" if pilih.aliran(s.satuan) else "rata")) for s, r in zip(seri, g["seri"])]
    f = seri[0].freq
    awal = str(g.get("mulai") or P.AWAL[f])
    temuan = [t for s in seri for t in periksa.seri(s, awal, hari_ini)]
    if any(t[0] == "TAHAN" for t in temuan):
        raise Ditahan("; ".join(t[1] for t in temuan if t[0] == "TAHAN"))
    if g.get("bentuk") == "sebar":
        x = [k for k in sorted(seri[0].data) if k >= awal and k in seri[1].data]
        if len(x) < 5:
            raise Ditahan(f"grafik sebar butuh minimal 5 titik, baru ada {len(x)}")
        jenis = "sebar"
    elif f == "H":
        x = sorted({k for s in seri for k in s.data if k >= awal})
        jenis = g.get("jenis", "garis")
    else:
        ada = [k for s in seri for k in s.data if k >= awal]
        x = P.deret(awal, max(ada), f)
        while x and all(s.data.get(x[0]) is None for s in seri):
            x = x[1:]
        jenis = g.get("jenis") or pilih.satu(seri[0].salin({k: v for k, v in seri[0].data.items() if k >= awal}), len(seri))
    spec = {"id": g.get("id") or "".join(c if c.isalnum() else "-" for c in g["judul"].lower()).strip("-"), "judul": g["judul"], "bahasa": bhs,
            "freq": f, "jenis": jenis, "x": x, "seri": []}
    if jenis == "sebar":
        spec["titik"] = x
    fakta = []
    for s, r in zip(seri, g["seri"]):
        nilai = [s.data.get(k) for k in x]
        des = r.get("desimal", desimal(nilai, s.satuan))
        j = r.get("jenis") or (jenis if g.get("jenis") or jenis in ("tumpuk", "sebar") else
                               pilih.satu(s.salin({k: v for k, v in s.data.items() if k >= awal}), len(seri)))
        spec["seri"].append({"nama": s.nama, "satuan": s.satuan, "desimal": des, "jenis": j, "nilai": [None if v is None else round(v, 6) for v in nilai]})
        fakta.append(bacaan(s, x, des, bhs))
    if jenis == "tumpuk" and len({s.satuan for s in seri}) == 1:
        jml = seri[0].salin({k: sum(s.data[k] for s in seri) for k in seri[0].data if all(k in s.data for s in seri)}, nama="Total")
        fakta.insert(0, bacaan(jml, x, spec["seri"][0]["desimal"], bhs))
    if g.get("acuan"):
        spec["acuan"] = g["acuan"]
    return _tutup(spec, seri, g, temuan, fakta)


def _kategori(g, bhs, hari_ini):
    """Membandingkan beberapa seri pada satu ukuran: nilai terakhir, periode tertentu, atau perubahan sejak tanggal acuan."""
    seri = [ambil(r, hari_ini) for r in g["seri"]]
    ukur, nilai, tgl, temuan = g.get("ukuran", "terakhir"), [], [], []
    for s in seri:
        ks = sorted(s.data)
        if isinstance(ukur, dict) and "perubahan_sejak" in ukur:
            a = max((k for k in ks if k <= str(ukur["perubahan_sejak"])), default=None)
            if a is None:
                raise Ditahan(f"{s.nama}: tidak ada data pada/sebelum {ukur['perubahan_sejak']}")
            nilai.append((s.data[ks[-1]] / s.data[a] - 1) * 100)
            tgl.append(ks[-1])
            temuan += periksa.seri(s, a, hari_ini)
        elif isinstance(ukur, dict):                       # jumlah: [2026-Q1, 2026-Q2, 2026-Q3]
            kur = [s.data.get(k) for k in ukur["jumlah"]]
            if None in kur:
                raise Ditahan(f"{s.nama}: ada periode kosong di {ukur['jumlah']}")
            nilai.append(sum(kur))
            tgl.append(ukur["jumlah"][-1])
        else:
            k = ks[-1] if ukur == "terakhir" else str(ukur)
            nilai.append(s.data[k])
            tgl.append(k)
    satuan = "%" if isinstance(ukur, dict) and "perubahan_sejak" in ukur else seri[0].satuan
    if satuan != "%" and len({s.satuan for s in seri}) > 1:
        raise Ditahan("satuan antarkategori berbeda, tidak bisa dibandingkan")
    wf = g["bentuk"] == "waterfall"
    if wf:                                                 # total akhir harus sama dengan penjumlahan langkahnya
        selisih = abs(sum(nilai[:-1]) - nilai[-1])
        if selisih > 0.005 * max(abs(v) for v in nilai):
            raise Ditahan(f"waterfall tidak menjumlah: selisih {selisih:g}")
    spec = {"id": g.get("id") or "".join(c if c.isalnum() else "-" for c in g["judul"].lower()).strip("-"), "judul": g["judul"], "bahasa": bhs, "freq": "",
            "jenis": "waterfall" if wf else g.get("jenis") or pilih.kategori(nilai, g.get("porsi")), "kategori": [s.nama for s in seri], "porsi": bool(g.get("porsi")),
            "tanda": satuan == "%", "x": [], "seri": [{"nama": g.get("nama_ukuran", g["judul"]), "satuan": satuan, "desimal": g.get("desimal", 1 if satuan == "%" else desimal(nilai, satuan)), "nilai": [round(v, 6) for v in nilai]}]}
    d = spec["seri"][0]["desimal"]
    n = lambda v: bersatuan(v, d, satuan, bhs)
    if wf:
        fakta = [{"teks": f"{seri[-1].nama} {n(nilai[-1])}, atau {tulis(nilai[-1] / nilai[0] * 100, 1, bhs)}% dari {seri[0].nama.lower()} {n(nilai[0])}."}]
    else:
        hi, lo = max(range(len(nilai)), key=nilai.__getitem__), min(range(len(nilai)), key=nilai.__getitem__)
        porsi = f" ({tulis(nilai[hi] / sum(nilai) * 100, 1, bhs)}% dari total)" if g.get("porsi") else ""
        fakta = [{"teks": f"Tertinggi {seri[hi].nama} {n(nilai[hi])}{porsi}, terendah {seri[lo].nama} {n(nilai[lo])}."}]
        if satuan == "%":
            fakta[0]["teks"] += f" Data s.d. {label(max(tgl), seri[0].freq, bhs)}."
    return _tutup(spec, seri, g, temuan, fakta)


def _tutup(spec, seri, g, temuan, fakta):
    src = list(dict.fromkeys(s.sumber for s in seri if s.sumber))
    spec["sumber"] = (("Source: " if spec["bahasa"] == "en" else "Sumber: ") + ", ".join(src)) if src else ""
    unit = {s["satuan"] for s in spec["seri"] if s["satuan"]}
    spec["subjudul"] = g.get("subjudul") or (next(iter(unit)) if len(unit) == 1 and spec["jenis"] != "sebar" else "")
    cat = list(dict.fromkeys(c for s in seri for c in s.catatan)) + ([g["catatan"]] if g.get("catatan") else [])
    isian = sorted({q for s in seri for q in s.isian if q[1] in spec["x"]})
    for tk in dict.fromkeys(q[0] for q in isian):
        cat.append(f"{tk} {', '.join(label(q[1], 'K') for q in isian if q[0] == tk)} diambil dari kolom pembanding laporan tahun berikutnya")
    kosong = [t[1] for t in temuan if t[0] == "CATAT" and "kosong di" in t[1]]
    spec["catatan"] = ". ".join(cat + kosong)
    spec["bacaan"] = g.get("bacaan") or " ".join(f["teks"] for f in fakta[:2])
    spec["fakta"], spec["temuan"] = fakta, temuan
    spec["alternatif"] = pilih.alternatif(spec)
    return spec


def cepat(path, sheet=None, judul=None, jenis=None, bhs="id", mulai=None) -> list[dict]:
    """File mentah -> grafik tanpa resep. Kolom bersatuan sama digabung; satuan berbeda dipisah."""
    t = D.berkas(path, sheet=sheet)
    nama, out = judul or Path(path).stem.replace("_", " "), []
    kel = {}
    for s in t["seri"]:
        kel.setdefault(s.satuan, []).append(s)
    for u, ss in kel.items():
        for i in range(0, len(ss), 4):                       # lebih dari 4 garis sulit dibaca
            b = ss[i:i + 4]
            jd = nama if len(t["seri"]) <= 4 and len(kel) == 1 else f"{nama}: {', '.join(s.nama for s in b)}"
            if t["jenis"] == "waktu":
                f = b[0].freq
                aw = mulai or (P.AWAL[f] if sum(k >= P.AWAL[f] for k in b[0].data) >= 2 else min(b[0].data))
                x = sorted({k for s in b for k in s.data if k >= aw}) if f == "H" else P.deret(max(aw, min(min(s.data) for s in b)), max(max(s.data) for s in b), f)
                tem = [q for s in b for q in periksa.seri(s, aw)]
                if any(q[0] == "TAHAN" for q in tem):
                    raise Ditahan("; ".join(q[1] for q in tem))
                j = jenis or pilih.satu(b[0], len(b))
                sp = {"id": f"grafik-{len(out) + 1}", "judul": jd, "bahasa": bhs, "freq": f, "jenis": j, "x": x, "seri": []}
                fk = []
                for s in b:
                    v = [s.data.get(k) for k in x]
                    d = desimal(v, s.satuan)
                    sp["seri"].append({"nama": s.nama, "satuan": s.satuan, "desimal": d, "jenis": j, "nilai": v})
                    fk.append(bacaan(s, x, d, bhs))
                out.append(_tutup(sp, b, {"catatan": "; ".join(t["catatan"])} if t["catatan"] else {}, tem, fk))
            else:
                for s in b:
                    v = [s.data.get(i) for i in range(len(t["kategori"]))]
                    sp = {"id": f"grafik-{len(out) + 1}", "judul": jd if len(b) == 1 else f"{nama}: {s.nama}", "bahasa": bhs, "freq": "", "jenis": jenis or "peringkat", "porsi": all(q and q > 0 for q in v),
                          "kategori": t["kategori"], "x": [], "seri": [{"nama": s.nama, "satuan": s.satuan, "desimal": desimal(v, s.satuan), "nilai": v}]}
                    isi = [(q, k) for q, k in zip(v, t["kategori"]) if q is not None]
                    out.append(_tutup(sp, [s], {}, [], [{"teks": f"Tertinggi {max(isi)[1]}, terendah {min(isi)[1]}."}]))
    return out


def buka(path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def semua(path, hari_ini=None) -> dict:
    """Seluruh resep -> {'judul', 'bagian': [{'judul', 'grafik': [spec]}], 'ditahan': [...]}. Satu grafik gagal tidak menghentikan yang lain."""
    r = buka(path)
    out = {"judul": r["judul"], "bahasa": r.get("bahasa", "id"), "bagian": [], "ditahan": []}
    for b in r["bagian"]:
        isi = []
        for g in b["grafik"]:
            try:
                isi.append(rakit(g, out["bahasa"], hari_ini))
            except (Ditahan, KeyError, ValueError, FileNotFoundError) as e:
                out["ditahan"].append({"grafik": g["judul"], "alasan": str(e).strip("'\"")})
        out["bagian"].append({"judul": b["judul"], "grafik": isi})
    return out

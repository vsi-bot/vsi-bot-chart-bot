"""Pembaca data. Semua sumber diubah menjadi objek Seri yang bentuknya sama."""
import csv
import datetime as dt
import json
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import openpyxl

from . import periode as P

FOLDER = Path(os.getenv("CHART_DATA", "data"))


@dataclass
class Seri:
    nama: str
    freq: str
    data: dict                      # kunci periode -> angka
    satuan: str = ""
    sumber: str = ""
    catatan: list = field(default_factory=list)
    isian: set = field(default_factory=set)      # periode yang diambil dari kolom pembanding

    def salin(self, data=None, **ubah):
        x = Seri(self.nama, self.freq, dict(self.data if data is None else data), self.satuan, self.sumber, list(self.catatan), set(self.isian))
        for k, v in ubah.items():
            setattr(x, k, v)
        return x


def angka(v):
    """Angka dari sel. Tulisan gaya Indonesia (1.234,5) dan Inggris (1,234.5) sama-sama dibaca; yang ragu -> None."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if v == v and abs(v) != float("inf") else None
    s = str(v).strip().replace("\u00a0", "").replace(" ", "")
    s = re.sub(r"^(Rp|US\$|USD|IDR|\$)", "", s, flags=re.I)
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").rstrip("%").replace("\u2212", "-")
    if re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+(,\d+)?", s) and ("," in s or s.count(".") > 1):
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+(\.\d+)?", s) and ("." in s or s.count(",") > 1):
        s = s.replace(",", "")
    elif re.fullmatch(r"[+-]?\d+,\d+", s):
        if re.fullmatch(r"[+-]?[1-9]\d{0,2},\d{3}", s):
            return None              # "1,234": bisa ribuan, bisa desimal
        s = s.replace(",", ".")
    elif re.fullmatch(r"[+-]?[1-9]\d{0,2}\.\d{3}", s):
        return None                  # "1.234": sama ragunya
    try:
        x = float(s)
    except ValueError:
        return None
    return -x if neg else x


def gaya_angka(kolom) -> str | None:
    """'ID' (1.234,5) atau 'EN' (1,234.5), dinilai dari seluruh isi kolom supaya "1.234" tidak ditebak sendirian."""
    t = [re.sub(r"[^\d.,]", "", v) for v in kolom if isinstance(v, str) and re.search(r"\d", v)]
    tanda = {"ID": 0, "EN": 0}
    ragu = set()
    for x in t:
        if "," in x and "." in x:
            tanda["ID" if x.rfind(",") > x.rfind(".") else "EN"] += 1
        elif x.count(".") > 1:
            tanda["ID"] += 1
        elif x.count(",") > 1:
            tanda["EN"] += 1
        elif re.fullmatch(r"[1-9]\d{0,2}[.,]\d{3}", x):
            ragu.add(x[-4])
        elif "," in x:
            tanda["ID"] += 1
        elif "." in x:
            tanda["EN"] += 1
    if tanda["ID"] and tanda["EN"]:
        return None
    if tanda["ID"] or tanda["EN"]:
        return max(tanda, key=tanda.get)
    if len(ragu) == 1:                          # semua "1.234" / semua "1,234": pemisah ribuan
        return "ID" if ragu == {"."} else "EN"
    return None if ragu else "EN"


def angka_kolom(kolom) -> list:
    g = gaya_angka(kolom)
    def ubah(v):
        if isinstance(v, str) and g:
            buang, des = (".", ",") if g == "ID" else (",", ".")
            v = v.replace(buang, "")
            v = v.replace(des, ".")
            x = re.sub(r"[^\d.()+%\u2212-]", "", re.sub(r"^\s*(Rp|US\$|USD|IDR|\$)", "", v, flags=re.I)) if re.fullmatch(
                r"\s*(Rp|US\$|USD|IDR|\$)?[\s\d.()+%\u2212-]+", v, flags=re.I) else ""
            neg = x.startswith("(") and x.endswith(")")
            try:
                n = float(x.strip("()").rstrip("%").replace("\u2212", "-"))
                return -n if neg else n
            except ValueError:
                return None
        return angka(v)
    return [ubah(v) for v in kolom]


@lru_cache(maxsize=8)
def _buku(path, _mtime):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    return {ws.title: [r for r in ws.iter_rows(values_only=True) if any(c is not None for c in r)] for ws in wb}


def _xlsx(path: Path) -> dict:
    return _buku(str(path), path.stat().st_mtime)


def _satuan(judul: str) -> str:
    m = re.search(r"\(([^()]*)\)\s*$", judul or "")
    return m[1] if m else ""


# ------------------------------------------------------------ sumber bot kita
def industri(tab: str, kolom: str = "", path=None) -> Seri:
    """Database Industri: satu tab per indikator. `kolom` = potongan judul kolom bila nilainya lebih dari satu."""
    buku = _xlsx(Path(path or FOLDER / "industri.xlsx"))
    if tab not in buku:
        raise KeyError(f"tab '{tab}' tidak ada di Database Industri")
    kepala, *baris = buku[tab]
    calon = [i for i, h in enumerate(kepala) if i and h and h not in ("Sumber", "Diperbarui", "Link") and kolom.lower() in h.lower()]
    if not calon:
        raise KeyError(f"kolom '{kolom}' tidak ada di tab '{tab}'")
    i, isrc = calon[0], kepala.index("Sumber")
    data, freq, src, paruh = {}, None, "", {}
    for r in baris:
        p, v = P.baca(r[0]), angka(r[i])
        m = re.fullmatch(r"(\d{4}-\d\d) P[12]", str(r[0] or ""))
        if m and v is not None:                              # HBA/HMA: dua periode per bulan
            paruh.setdefault(m[1], []).append(v)
            src = r[isrc] or src
        elif p and v is not None:
            freq, data[p[1]], src = p[0], v, r[isrc] or src
    if paruh:
        freq = "M"
        data.update({k: sum(v) / len(v) for k, v in paruh.items()})
    asal = {"tv": "TradingView", "yahoo": "Yahoo Finance", "westmetall": "LME (Westmetall)"}.get(src.split(" ")[0], src)
    asal = {"BPS WebAPI": "BPS"}.get(asal, "Kementerian ESDM" if asal.startswith("Kepmen ESDM") else asal)
    s = Seri(re.sub(r"\s*\([^()]*\)\s*$", "", kepala[i]), freq, data, _satuan(kepala[i]), asal)
    if paruh:
        s.catatan.append("Bulan dengan dua periode penetapan memakai rata-ratanya")
    return s


def makro(kode: str, path=None) -> Seri:
    """Economic Outlook Data. `kode` = 'NEGARA|Nama event', mis. 'ID|Interest Rate Decision'."""
    negara, event = kode.split("|", 1)
    for baris in _xlsx(Path(path or FOLDER / "makro.xlsx")).values():
        kep = baris[0] if baris else ()
        if "Event" not in kep or "Actual" not in kep:
            continue
        k = {n: kep.index(n) for n in ("Bulan", "Actual", "Satuan", "Negara", "Event", "Sumber", "Tanggal rilis (WIB)")}
        if not any(r[k["Negara"]] == negara and r[k["Event"]] == event for r in baris[1:3]):
            continue
        data, tgl, unit, src = {}, {}, "", ""
        for r in baris[1:]:
            p, v, rilis = P.baca(r[k["Bulan"]]), angka(r[k["Actual"]]), str(r[k["Tanggal rilis (WIB)"]] or "")
            if p and v is not None and rilis >= tgl.get(p[1][:7], ""):         # revisi/rilis terbaru yang dipakai
                data[p[1][:7]], tgl[p[1][:7]] = v, rilis
                unit, src = r[k["Satuan"]] or unit, r[k["Sumber"]] or src
        freq = "M"
        if "GDP Growth" in event or "Current Account to GDP" in event:
            freq, data = "K", {P.turunkan(x, "M", "K"): v for x, v in data.items()}
        return Seri(event, freq, data, {"B$": "USD miliar"}.get(unit, unit), src)
    raise KeyError(f"indikator '{kode}' tidak ada di Economic Outlook Data")


KODE_Q = {"tw1": 1, "tw2": 2, "tw3": 3, "audit": 4}
SALDO = "bs_"                       # akun neraca: posisi akhir periode, tidak dikurangi kuartal sebelumnya


def _kumulatif(ticker: str, folder=None) -> tuple[dict, str]:
    """Gabungkan data laporan (2025+) dan riwayat (2021-2024). Periode yang hilang diisi kolom pembanding laporan
    tahun berikutnya."""
    f = Path(folder or FOLDER)
    cur, prior, uang = {}, {}, set()
    for nama in (f"{ticker}_riwayat.json", f"{ticker}.json"):
        if (f / nama).exists():
            for k, v in json.loads((f / nama).read_text(encoding="utf-8"))["periods"].items():
                th, kode = k.split("-")
                uang.add(v.get("currency"))
                cur[(int(th), KODE_Q[kode])] = v["cur"]
                if v.get("prior"):
                    prior[(int(th) - 1, KODE_Q[kode])] = v["prior"]
    if not cur:
        raise KeyError(f"data {ticker} tidak ditemukan")
    if len(uang) > 1:
        raise ValueError(f"{ticker}: mata uang berubah antarperiode {sorted(map(str, uang))}, perlu dicek")
    return {"cur": cur, "prior": prior}, uang.pop() or "IDR"


def emiten(ticker: str, akun: str, folder=None, kumulatif=False) -> Seri:
    """Akun laporan keuangan per kuartal tunggal. Akun laba rugi/arus kas = kumulatif dikurangi kumulatif sebelumnya."""
    d, uang = _kumulatif(ticker, folder)
    kum, pakai = {}, []
    for p in sorted(set(d["cur"]) | set(d["prior"])):
        v = d["cur"].get(p, {}).get(akun)
        # Neraca di kolom pembanding adalah posisi Desember tahun lalu, jadi hanya sah untuk 4Q.
        if v is None and not (akun.startswith(SALDO) and p[1] != 4):
            v = d["prior"].get(p, {}).get(akun)
            if v is not None:
                pakai.append(p)
        if v is not None:
            kum[p] = v
    data = {}
    for (th, q), v in kum.items():
        if akun.startswith(SALDO) or kumulatif or q == 1:
            data[f"{th}-Q{q}"] = v
        elif (th, q - 1) in kum:
            data[f"{th}-Q{q}"] = v - kum[(th, q - 1)]
    if not data:
        raise KeyError(f"akun '{akun}' tidak ada di data {ticker}")
    s = Seri(f"{ticker} {akun}", "K", data, uang, "Laporan keuangan perusahaan")
    s.isian = {(ticker, f"{th}-Q{q}") for th, q in pakai}
    return s


# ------------------------------------------------------------ data mentah bebas
def tabel(path, sheet=None) -> list[list]:
    path = Path(path)
    if path.suffix.lower() in (".csv", ".tsv", ".txt"):
        teks = path.read_text(encoding="utf-8-sig")
        try:
            pemisah = csv.Sniffer().sniff(teks[:4000], delimiters=",;\t|").delimiter
        except csv.Error:
            pemisah = ","
        return [r for r in csv.reader(teks.splitlines(), delimiter=pemisah) if any(c.strip() for c in r)]
    buku = _xlsx(path)
    return [list(r) for r in (buku[sheet] if sheet else next(iter(buku.values())))]


def berkas(path, kolom=None, sheet=None, sumber="") -> dict:
    """CSV/Excel mentah -> {'jenis': 'waktu'|'kategori', 'seri': [Seri], 'kategori': [...], 'catatan': [...]}.

    Baris judul, kolom periode, dan arah tabel dikenali sendiri. Periode boleh menurun (baris) atau mendatar (kolom)."""
    t = [list(r) for r in tabel(path, sheet)]
    lebar = max(map(len, t))
    t = [r + [None] * (lebar - len(r)) for r in t]
    if max((sum(P.baca(c) is not None for c in r[1:]) for r in t[:10]), default=0) >= 3 and \
            sum(P.baca(r[0]) is not None for r in t) < 3:
        k = max(range(min(10, len(t))), key=lambda i: sum(P.baca(c) is not None for c in t[i][1:]))
        t = [list(c) for c in zip(*t[k:])]                             # periode mendatar -> diputar
    skor = [sum(P.baca(r[j]) is not None for r in t) for j in range(lebar if len(t[0]) == lebar else len(t[0]))]
    jp = max(range(len(skor)), key=skor.__getitem__)
    waktu = skor[jp] >= max(2, 0.6 * (len(t) - 1))
    mulai = next((i for i, r in enumerate(t) if (P.baca(r[jp]) if waktu else any(angka(c) is not None for c in r[1:]))), 1)
    kepala = [str(c or "").strip() for c in (t[mulai - 1] if mulai else [""] * len(t[0]))]
    isi, cat = t[mulai:], []
    kol0 = jp if waktu else 0
    seri, kategori = [], [str(r[0]) for r in isi]
    freqs = {P.baca(r[jp])[0] for r in isi if P.baca(r[jp])} if waktu else set()
    if len(freqs) > 1:
        raise ValueError(f"satu kolom memuat beberapa frekuensi {sorted(freqs)}; pisahkan dulu")
    for j, h in enumerate(kepala):
        if j == kol0 or (kolom and h not in kolom):
            continue
        nilai = angka_kolom([r[j] for r in isi])
        terisi = [r[j] for r in isi if r[j] not in (None, "", "-")]
        if not terisi or sum(v is not None for v in nilai) < 0.5 * len(terisi):
            if terisi:
                cat.append(f"kolom '{h}' dilewati: bukan angka atau formatnya meragukan")
            continue
        gagal = len(terisi) - sum(v is not None for v in nilai)
        if gagal:
            cat.append(f"kolom '{h}': {gagal} sel tidak terbaca dan dikosongkan")
        if waktu:
            data = {}
            for r, v in zip(isi, nilai):
                p = P.baca(r[jp])
                if p and v is not None:
                    if p[1] in data:
                        cat.append(f"kolom '{h}': periode {p[1]} ganda, yang terakhir dipakai")
                    data[p[1]] = v
            seri.append(Seri(re.sub(r"\s*\([^()]*\)\s*$", "", h) or f"Kolom {j + 1}", freqs.copy().pop(), data, _satuan(h), sumber))
        else:
            seri.append(Seri(re.sub(r"\s*\([^()]*\)\s*$", "", h) or f"Kolom {j + 1}", "", dict(enumerate(nilai)), _satuan(h), sumber))
    if not seri:
        raise ValueError(f"tidak ada kolom angka yang bisa dibaca di {Path(path).name}")
    return {"jenis": "waktu" if waktu else "kategori", "seri": seri, "kategori": kategori, "catatan": cat}


def buang_hari_ini(s: Seri, hari_ini: dt.date | None = None) -> Seri:
    """Harga harian tanggal berjalan belum final (pasar masih buka), jadi tidak ikut ditampilkan."""
    if s.freq != "H":
        return s
    h = (hari_ini or dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()).isoformat()
    return s.salin({k: v for k, v in s.data.items() if k < h})

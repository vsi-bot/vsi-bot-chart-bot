"""Pemeriksaan data sebelum digambar. Hasilnya daftar temuan: (tingkat, pesan). TAHAN = grafik tidak dibuat."""
import datetime as dt
import statistics as st

from . import periode as P

BASI = {"H": 10, "M": 100, "K": 160, "T": 500}      # hari sejak akhir periode terakhir


def akhir_periode(k, freq):
    if freq == "H":
        return dt.date.fromisoformat(k)
    b = {"M": lambda: int(k[5:7]), "K": lambda: int(k[-1]) * 3, "T": lambda: 12}[freq]()
    th = int(k[:4]) + (b == 12)
    return dt.date(th, b % 12 + 1, 1) - dt.timedelta(days=1)


def seri(s, awal=None, hari_ini=None) -> list[tuple[str, str]]:
    out, hari_ini = [], hari_ini or dt.date.today()
    ks = [k for k in sorted(s.data) if not awal or k >= awal]
    if len(ks) < 2:
        return [("TAHAN", f"{s.nama}: hanya {len(ks)} titik data di rentang tampil")]
    if s.freq != "H":
        bolong = [k for k in P.deret(ks[0], ks[-1], s.freq) if k not in s.data]
        if bolong:
            out.append(("CATAT", f"{s.nama}: kosong di {', '.join(bolong[:8])}{' ...' if len(bolong) > 8 else ''}"))
    if awal and s.freq != "H" and ks[0] > awal:
        out.append(("CATAT", f"{s.nama}: data baru ada sejak {ks[0]}"))
    umur = (hari_ini - akhir_periode(ks[-1], s.freq)).days
    if umur > BASI[s.freq]:
        out.append(("CATAT", f"{s.nama}: data terakhir {ks[-1]}, sudah {umur} hari"))
    if s.freq == "H" and len(ks) > 30:                # harga menyimpang sehari lalu kembali = kemungkinan salah cetak
        v = [s.data[k] for k in ks]
        ged = st.median(abs(b / a - 1) for a, b in zip(v, v[1:]) if a) or 1e-9
        for i in range(1, len(v) - 1):
            a, b, c = v[i - 1:i + 2]
            if a > 0 and c > 0 and min(abs(b / a - 1), abs(b / c - 1)) > max(0.12, 15 * ged) and abs(c / a - 1) < 0.05:
                out.append(("CEK", f"{s.nama}: {ks[i]} = {b:g} menyimpang dari hari sebelum/sesudahnya ({a:g}/{c:g})"))
    return out

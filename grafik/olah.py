"""Pengolahan seri. Periode yang bahannya kosong menghasilkan kosong, tidak pernah ditebak."""
from . import periode as P
from .data import Seri


def yoy(s: Seri) -> Seri:
    if s.freq == "H":
        raise ValueError("YoY harian: ubah dulu ke bulanan")
    return _tumbuh(s, {"M": 12, "K": 4, "T": 1}[s.freq], "YoY")


def berurutan(s: Seri) -> Seri:
    """Pertumbuhan terhadap periode sebelumnya (MoM/QoQ)."""
    return _tumbuh(s, 1, {"M": "MoM", "K": "QoQ", "T": "YoY"}[s.freq])


def _tumbuh(s, n, tag):
    out = {}
    for k, v in s.data.items():
        a = s.data.get(P.geser(k, s.freq, -n))
        if a is not None and a > 0:              # basis nol/negatif: persen pertumbuhan tidak bermakna
            out[k] = (v / a - 1) * 100
    return s.salin(out, satuan="%", nama=f"{s.nama} {tag}")


def skala(s: Seri, bagi: float, satuan: str) -> Seri:
    return s.salin({k: v / bagi for k, v in s.data.items()}, satuan=satuan)


def ttm(s: Seri) -> Seri:
    """Jumlah empat kuartal terakhir; keempatnya harus ada."""
    out = {}
    for k in s.data:
        q = [s.data.get(P.geser(k, "K", -i)) for i in range(4)]
        if None not in q:
            out[k] = sum(q)
    return s.salin(out)


def rasio(a: Seri, b: Seri, nama: str) -> Seri:
    return a.salin({k: v / b.data[k] * 100 for k, v in a.data.items() if b.data.get(k)}, nama=nama, satuan="%",
                   catatan=list(dict.fromkeys(a.catatan + b.catatan)), isian=a.isian | b.isian)


def indeks(s: Seri, awal: str) -> Seri:
    """Angka awal rentang = 100, untuk membandingkan seri yang satuannya berbeda."""
    k0 = next((k for k in sorted(s.data) if k >= awal and s.data[k] > 0), None)
    return s.salin({k: v / s.data[k0] * 100 for k, v in s.data.items()}, satuan=f"indeks, {k0} = 100") if k0 else s.salin({})


def gabung(s: Seri, freq: str, cara="rata") -> Seri:
    """Harian -> bulanan/kuartalan/tahunan. cara: rata | akhir | jumlah."""
    if P.FREQ.index(freq) <= P.FREQ.index(s.freq):
        return s
    kel = {}
    for k in sorted(s.data):
        kel.setdefault(P.turunkan(k, s.freq, freq), []).append(s.data[k])
    penuh = {("M", "K"): 3, ("M", "T"): 12, ("K", "T"): 4}.get((s.freq, freq))
    if cara == "jumlah" and penuh:               # jumlah hanya sah bila periodenya lengkap
        kel = {k: v for k, v in kel.items() if len(v) == penuh}
    f = {"rata": lambda v: sum(v) / len(v), "akhir": lambda v: v[-1], "jumlah": sum}[cara]
    return s.salin({k: f(v) for k, v in kel.items()}, freq=freq)


def isi_maju(s: Seri, sampai: str | None = None) -> Seri:
    """Suku bunga kebijakan: nilai berlaku sampai keputusan berikutnya."""
    out, akhir = {}, None
    ks = sorted(s.data)
    for k in P.deret(ks[0], max(ks[-1], sampai or ks[-1]), s.freq):
        akhir = s.data.get(k, akhir)
        out[k] = akhir
    return s.salin(out)

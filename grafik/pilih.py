"""Memilih jenis grafik dari bentuk data. Resep boleh menimpa lewat `jenis:`."""
import re

ALIRAN = re.compile(r"ton|unit|set|usd (juta|miliar)|rp|idr|orang|barel$|kendaraan", re.I)
HARGA = re.compile(r"/|indeks|index|%|kurs|per ", re.I)


def aliran(satuan: str) -> bool:
    """Volume/nilai per periode (cocok batang), bukan harga, indeks, atau persen (cocok garis)."""
    return bool(ALIRAN.search(satuan or "")) and not HARGA.search(satuan or "")


def _diam(s):
    v = [s.data[k] for k in sorted(s.data)]
    return len(v) > 5 and sum(a == b for a, b in zip(v, v[1:])) / (len(v) - 1) >= 0.5


def satu(s, n_seri=1) -> str:
    """Jenis untuk satu seri berdasar waktu."""
    if s.freq == "H":
        return "garis"
    if s.satuan == "%" and _diam(s):
        return "tangga"                                   # suku bunga kebijakan
    if min(s.data.values()) < 0 < max(s.data.values()) and n_seri == 1:
        return "batang"                                   # surplus/defisit: garis nol harus terlihat
    if aliran(s.satuan):
        return "batang" if len(s.data) * n_seri <= 72 else "garis"
    return "garis"


def kategori(nilai, porsi=False) -> str:
    v = [x for x in nilai if x is not None]
    return "donat" if porsi and len(v) >= 2 and all(x > 0 for x in v) else "peringkat"


# Jenis yang masuk akal untuk ditukar lewat tombol di versi interaktif.
def alternatif(spec) -> list[str]:
    j, satuan = spec["jenis"], {s["satuan"] for s in spec["seri"]}
    if j in ("sebar", "waterfall") or len(satuan) > 1:
        return []
    if j in ("peringkat", "donat"):
        v = spec["seri"][0]["nilai"]
        return ["peringkat", "donat"] if spec.get("porsi") and all(x and x > 0 for x in v) else []
    if spec["freq"] == "H":
        return ["garis", "area"]
    out = ["garis", "batang", "area"]
    if j == "tumpuk":
        out = ["tumpuk", "batang", "garis"]
    if any(s.get("jenis") == "tangga" for s in spec["seri"]) or j == "tangga":
        out = ["asli", "garis", "batang"]
    return out

"""Periode: H = harian, M = bulanan, K = kuartalan, T = tahunan.

Kunci baku (dipakai di semua tempat): H '2026-12-29', M '2026-11', K '2026-Q3', T '2026'.
"""
import datetime as dt
import re

FREQ = ("H", "M", "K", "T")
# Awal rentang tampil yang diseragamkan. Data sebelum ini tetap dibaca untuk menghitung YoY.
AWAL = {"H": "2024-01-01", "M": "2024-01", "K": "2022-Q1", "T": "2022"}
_BLN = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "mei": 5, "jun": 6, "jul": 7, "aug": 8, "agu": 8, "ags": 8,
        "sep": 9, "oct": 10, "okt": 10, "nov": 11, "dec": 12, "des": 12}


def baca(v):
    """Ubah tulisan/tanggal menjadi (frekuensi, kunci), atau None bila bukan periode."""
    if isinstance(v, dt.datetime):
        v = v.date()
    if isinstance(v, dt.date):
        return "H", v.isoformat()
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return ("T", str(int(v))) if v == int(v) and 1990 <= v <= 2100 else None
    s = str(v or "").strip()
    m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)(?:[ T].*)?", s)
    if m:
        try:
            return "H", dt.date(*map(int, m.groups())).isoformat()
        except ValueError:
            return None
    m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", s)       # hari/bulan/tahun (Indonesia)
    if m:
        try:
            return "H", dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            return None
    m = re.fullmatch(r"(\d{4})[-/](\d{1,2})", s)
    if m and 1 <= int(m[2]) <= 12:
        return "M", f"{m[1]}-{int(m[2]):02d}"
    m = re.fullmatch(r"([A-Za-z]{3})[a-z]*\.?[ -]'?(\d{4}|\d{2})", s)
    if m and m[1].lower() in _BLN:
        th = int(m[2]) + (2000 if len(m[2]) == 2 else 0)
        return "M", f"{th}-{_BLN[m[1].lower()]:02d}"
    m = re.fullmatch(r"(\d{4})[- ]?[QK]([1-4])", s, re.I) or None
    if m:
        return "K", f"{m[1]}-Q{m[2]}"
    m = re.fullmatch(r"([1-4])Q'?(\d{4}|\d{2})", s, re.I) or re.fullmatch(r"[QK]([1-4])[ -]?'?(\d{4}|\d{2})", s, re.I)
    if m:
        th = int(m[2]) + (2000 if len(m[2]) == 2 else 0)
        return "K", f"{th}-Q{m[1]}"
    m = re.fullmatch(r"(?:FY)?(\d{4})|FY(\d{2})", s, re.I)
    if m:
        th = int(m[1]) if m[1] else 2000 + int(m[2])
        return ("T", str(th)) if 1990 <= th <= 2100 else None
    return None


def turunkan(kunci: str, dari: str, ke: str) -> str:
    """Kunci frekuensi rapat -> longgar (H->M, M->K, dst.)."""
    if dari == ke:
        return kunci
    th = kunci[:4]
    if ke == "T":
        return th
    bln = int(kunci[5:7]) if dari in "HM" else None
    if ke == "M" and dari == "H":
        return kunci[:7]
    if ke == "K" and bln:
        return f"{th}-Q{(bln + 2) // 3}"
    raise ValueError(f"tidak bisa mengubah {dari} menjadi {ke}")


def geser(kunci: str, freq: str, n: int) -> str:
    """Mundur/maju n periode (M, K, T)."""
    th = int(kunci[:4])
    if freq == "T":
        return str(th + n)
    dasar, per = (12, int(kunci[5:7])) if freq == "M" else (4, int(kunci[-1]))
    i = th * dasar + per - 1 + n
    return f"{i // dasar}-{i % dasar + 1:02d}" if freq == "M" else f"{i // dasar}-Q{i % dasar + 1}"


def deret(awal: str, akhir: str, freq: str) -> list[str]:
    """Semua periode berurutan, termasuk yang datanya kosong."""
    out = []
    while awal <= akhir and len(out) < 2000:
        out.append(awal)
        awal = geser(awal, freq, 1)
    return out


def setahun_lalu(kunci: str, freq: str) -> str:
    if freq != "H":
        return geser(kunci, freq, {"M": -12, "K": -4, "T": -1}[freq])
    d = dt.date.fromisoformat(kunci)
    try:
        return d.replace(year=d.year - 1).isoformat()
    except ValueError:
        return d.replace(year=d.year - 1, day=28).isoformat()

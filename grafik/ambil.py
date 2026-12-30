"""Mengambil data dari Google Drive lewat Apps Script (apps_script/JembatanGrafik.gs) dan menyimpan hasil ke sana.

Hanya data yang disebut resep yang diambil. Secret: GRAFIK_URL dan GRAFIK_TOKEN.
"""
import base64
import json
import os
import time
from pathlib import Path

import requests

NAMA_FILE = {"industri": "industri.xlsx", "makro": "makro.xlsx", "jisdor": "jisdor.csv"}


class Gagal(Exception):
    pass


def siap() -> bool:
    return bool(os.getenv("GRAFIK_URL") and os.getenv("GRAFIK_TOKEN"))


def panggil(aksi, coba=4, jeda=5, **isi):
    """Pesan galat tidak pernah memuat URL atau token: log repo publik bisa dibaca siapa saja."""
    akhir = ""
    for i in range(coba):
        if i:
            time.sleep(jeda * 2 ** (i - 1))
        try:
            r = requests.post(os.environ["GRAFIK_URL"].strip(), json={"token": os.environ["GRAFIK_TOKEN"].strip(), "aksi": aksi, **isi}, timeout=180)
        except requests.RequestException as e:
            akhir = f"koneksi ({type(e).__name__})"
            continue
        try:
            d = r.json()
        except ValueError:
            akhir = f"jawaban bukan JSON (HTTP {r.status_code}); cek deployment Web app: Who has access = Anyone"
            continue
        if d.get("ok"):
            return d
        akhir = str(d.get("error"))
        if akhir in ("token", "aksi", "nama", "kode", "nama file"):
            break                                          # salah isian; mengulang tidak menolong
    raise Gagal(f"Apps Script, {aksi} {isi.get('nama', '')} {isi.get('kode', '')}: {akhir}".replace("  ", " "))


def kebutuhan(resep: dict) -> tuple[set, set]:
    """Resep -> (sumber umum, kode emiten)."""
    umum, kode = set(), set()

    def telusur(o):
        if isinstance(o, dict):
            s = o.get("sumber")
            if s in ("industri", "makro"):
                umum.add(s)
            elif s == "emiten":
                kode.add(o["ticker"])
            elif s == "file" and o.get("file") == "jisdor.csv":
                umum.add("jisdor")
            for v in o.values():
                telusur(v)
        elif isinstance(o, list):
            for v in o:
                telusur(v)
    telusur(resep)
    return umum, kode


def _sah(nama: str, isi: bytes) -> bool:
    if nama.endswith(".xlsx"):
        return isi[:2] == b"PK"
    if nama.endswith(".json"):
        try:
            return bool(json.loads(isi).get("periods") is not None)
        except (ValueError, AttributeError):
            return False
    return isi.lstrip(b"\xef\xbb\xbf").startswith(b"tanggal")


def unduh(resep: dict, folder: Path) -> list[str]:
    """Isi folder data. Mengembalikan daftar kegagalan; sumber lain tetap diambil."""
    folder.mkdir(parents=True, exist_ok=True)
    umum, kode = kebutuhan(resep)
    tugas = [(NAMA_FILE[n], {"nama": n}) for n in sorted(umum)]
    for k in sorted(kode):
        tugas += [(f"{k}.json", {"nama": "emiten", "kode": k}), (f"{k}_riwayat.json", {"nama": "riwayat", "kode": k})]
    gagal = []
    for file, isi in tugas:
        (folder / file).unlink(missing_ok=True)             # data lama tidak boleh terpakai diam-diam
        try:
            d = panggil("ambil", **isi)["data"]
        except Gagal as e:
            gagal.append(str(e))
            if str(e).endswith(": token"):
                break
            continue
        if d is None:
            continue
        b = base64.b64decode(d)
        if _sah(file, b):
            (folder / file).write_bytes(b)
        else:
            gagal.append(f"{file}: isinya tidak sesuai")
    return gagal


def simpan(path: Path):
    panggil("simpan", nama=path.name, data=base64.b64encode(path.read_bytes()).decode())

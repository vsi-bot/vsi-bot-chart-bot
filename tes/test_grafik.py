import datetime as dt
import json
import sys
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import bot
from grafik import data as D, olah as O, periksa, periode as P, pilih, resep

HI = dt.date(2026, 12, 30)


@pytest.mark.parametrize("v,h", [("2026-12-29", ("H", "2026-12-29")), ("29/12/2026", ("H", "2026-12-29")), ("Mei 2026", ("M", "2026-05")), ("Agu-26", ("M", "2026-08")), ("Dec. 2026", ("M", "2026-12")),
                                 ("3Q26", ("K", "2026-Q3")), ("Q3 2026", ("K", "2026-Q3")), ("2026-Q3", ("K", "2026-Q3")), ("FY25", ("T", "2025")), (2025, ("T", "2025")), ("Total", None), (154.2, None), ("9M26", None), ("31/02/2026", None)])
def test_periode(v, h):
    assert P.baca(v) == h


def test_geser():
    assert P.geser("2026-01", "M", -1) == "2025-12" and P.geser("2026-Q1", "K", -4) == "2025-Q1" and P.setahun_lalu("2024-02-29", "H") == "2023-02-28"
    assert P.deret("2025-Q4", "2026-Q2", "K") == ["2025-Q4", "2026-Q1", "2026-Q2"]


def test_gaya_angka():
    assert D.angka_kolom(["1.234", "2.500", "12.000"]) == [1234, 2500, 12000]
    assert D.angka_kolom(["1.234", "0.5"]) == [1.234, 0.5]
    assert D.angka_kolom(["1.234,5", "12,1", "(3,5)", "Rp 7,0", "n.a."]) == [1234.5, 12.1, -3.5, 7.0, None]
    assert D.angka_kolom(["1,234.5", "-2,000"]) == [1234.5, -2000]
    assert D.angka_kolom(["5,2%", "-1,1%"]) == [5.2, -1.1]


def lk(tmp, nama, isi):
    (tmp / nama).write_text(json.dumps({"periods": {k: {"cur": c, "prior": p, "currency": "IDR"} for k, (c, p) in isi.items()}}))


def test_kuartal_tunggal_dan_pembanding(tmp_path):
    lk(tmp_path, "AAAA_riwayat.json", {"2024-tw1": ({"revenue": 10, "bs_cash": 5}, {}), "2024-tw3": ({"revenue": 36, "bs_cash": 7}, {}), "2024-audit": ({"revenue": 50, "bs_cash": 8}, {})})
    lk(tmp_path, "AAAA.json", {"2025-tw2": ({"revenue": 30, "bs_cash": 9}, {"revenue": 22, "bs_cash": 8})})
    s = D.emiten("AAAA", "revenue", tmp_path)
    assert s.data == {"2024-Q1": 10, "2024-Q2": 12, "2024-Q3": 14, "2024-Q4": 14}      # 2Q25 kosong: 1Q25 tidak ada
    assert s.isian == {("AAAA", "2024-Q2")}
    k = D.emiten("AAAA", "bs_cash", tmp_path).data
    assert "2024-Q2" not in k and k["2024-Q4"] == 8                                      # pembanding neraca = posisi Desember


def test_mata_uang_berubah_ditolak(tmp_path):
    (tmp_path / "BBBB.json").write_text(json.dumps({"periods": {"2025-tw1": {"cur": {"revenue": 1}, "currency": "IDR"}, "2025-tw2": {"cur": {"revenue": 2}, "currency": "USD"}}}))
    with pytest.raises(ValueError):
        D.emiten("BBBB", "revenue", tmp_path)


def S(f, d, u=""):
    return D.Seri("x", f, d, u)


def test_olah():
    s = S("K", {f"202{y}-Q{q}": y * 10 + q for y in (4, 5) for q in (1, 2, 3, 4)})
    assert O.yoy(s).data["2025-Q1"] == pytest.approx((51 / 41 - 1) * 100) and "2024-Q1" not in O.yoy(s).data
    assert O.yoy(S("T", {"2024": -5, "2025": 5})).data == {}
    assert O.ttm(s).data["2024-Q4"] == 170 and "2024-Q3" not in O.ttm(s).data
    assert O.gabung(S("M", {"2026-01": 1, "2026-02": 2}), "K", "jumlah").data == {}
    assert O.isi_maju(S("M", {"2026-01": 5, "2026-04": 6})).data == {"2026-01": 5, "2026-02": 5, "2026-03": 5, "2026-04": 6}


def test_harga_hari_ini_tidak_dipakai():
    assert D.buang_hari_ini(S("H", {"2026-12-29": 1, "2026-12-30": 2}), HI).data == {"2026-12-29": 1}


def test_pemeriksaan():
    d = {(dt.date(2026, 11, 1) + dt.timedelta(i)).isoformat(): 100 + i % 3 for i in range(55)}
    assert periksa.seri(S("H", d), hari_ini=HI) == []
    d["2026-11-20"] = 10
    assert any(t[0] == "CEK" for t in periksa.seri(S("H", d), hari_ini=HI))
    assert "2026-10" in periksa.seri(S("M", {"2026-09": 1, "2026-11": 2}), hari_ini=HI)[0][1]
    assert periksa.seri(S("M", {"2026-11": 1}), hari_ini=HI)[0][0] == "TAHAN"


def test_pilih():
    m = [f"2026-{i:02d}" for i in range(1, 11)]
    assert pilih.satu(S("M", dict(zip(m, [6, 6, 6, 5, 5, 5, 5, 6, 6, 6])), "%")) == "tangga"
    assert pilih.satu(S("M", dict(zip(m, range(1, 11))), "juta ton")) == "batang"
    assert pilih.satu(S("M", dict(zip(m, range(1, 11))), "USD/ton")) == "garis"
    assert pilih.satu(S("M", dict(zip(m, range(-5, 5))), "USD miliar")) == "batang"
    assert pilih.satu(S("H", {}, "USD miliar")) == "garis"


def test_satuan_teks():
    assert resep.bersatuan(154, 1, "USD/ton") == "USD 154,0/ton"
    assert resep.bersatuan(18458, 0, "Rp per USD") == "Rp18.458"
    assert resep.bersatuan(-1.61, 2, "USD miliar") == "-USD 1,61 miliar"
    assert resep.bersatuan(3.01, 2, "%") == "3,01%"


def test_berkas_mendatar_dan_berjudul(tmp_path):
    wb = openpyxl.Workbook()
    w = wb.active
    for r in [["PT Contoh Tbk"], [], ["Pos", "1Q25", "2Q25", "3Q25", "4Q25"], ["Pendapatan (Rp miliar)", 10, 12, None, 15], ["Laba (Rp miliar)", 1, 2, 3, 4]]:
        w.append(r)
    wb.save(tmp_path / "a.xlsx")
    t = D.berkas(tmp_path / "a.xlsx")
    assert t["jenis"] == "waktu" and [s.nama for s in t["seri"]] == ["Pendapatan", "Laba"] and t["seri"][0].data == {"2025-Q1": 10, "2025-Q2": 12, "2025-Q4": 15}
    (tmp_path / "b.csv").write_text("Bulan;Harga (USD/ton);Ekspor (juta ton);Catatan\nJan-26;1.100,5;30,1;x\nFeb-26;1.200,0;31,2;y\nMar-26;1.150,0;-;z\n")
    g = resep.cepat(tmp_path / "b.csv")
    assert [x["jenis"] for x in g] == ["garis", "batang"] and g[0]["seri"][0]["nilai"][0] == 1100.5 and g[1]["seri"][0]["nilai"] == [30.1, 31.2]
    (tmp_path / "c.csv").write_text("Negara,Ekspor (juta ton)\nTiongkok,200.5\nIndia,110.2\nJepang,30.1\n")
    assert resep.cepat(tmp_path / "c.csv")[0]["jenis"] == "peringkat"


def test_ujung_ke_ujung(tmp_path):
    """Semua jenis digambar; tiap label wajib ada, nilainya benar, dan tidak saling menimpa."""
    b = ["Bulan,A (%),B (%)"] + [f"{y}-{m:02d},{5 + (i * 7 % 11) / 10:.1f},{3 + (i * 5 % 13) / 10:.1f}" for i, (y, m) in enumerate((y, m) for y in (2024, 2025, 2026) for m in range(1, 12))]
    (tmp_path / "x.csv").write_text("\n".join(b))
    for j in ("garis", "batang", "area", "tangga", "tumpuk"):
        isi, lap = bot.main(["cepat", str(tmp_path / "x.csv"), "--jenis", j, "--hasil", str(tmp_path / j), "--tanpa-gambar"])
        assert (tmp_path / j / "x.pdf").read_bytes()[:4] == b"%PDF"
        for q in lap:
            assert not q["dibuang"] and not q["meluap"]
            assert {k for L in q["label"] for k in L["jenis"]} == {"terbaru", "tertinggi", "terendah"}
            K = [L["kotak"] for L in q["label"]]
            for i, a in enumerate(K):
                for c in K[i + 1:]:
                    assert a[0] + a[2] <= c[0] or c[0] + c[2] <= a[0] or a[1] + a[3] <= c[1] or c[1] + c[3] <= a[1]
            if j != "tumpuk":
                for s in isi["bagian"][0]["grafik"][0]["seri"]:
                    v = [x for x in s["nilai"] if x is not None]
                    for jenis, harap in (("tertinggi", max(v)), ("terendah", min(v)), ("terbaru", v[-1])):
                        L = next(L for L in q["label"] if L["seri"] == s["nama"] and jenis in L["jenis"])
                        assert float(L["teks"].replace(",", ".")) == pytest.approx(harap)


def test_hba_dua_periode_per_bulan(tmp_path):
    wb = openpyxl.Workbook()
    w = wb.active
    w.title = "HBA & HMA"
    for r in [["Periode", "HBA (USD/ton)", "Sumber", "Link"], ["2024-12", 120, "Kepmen ESDM 1 (OCR)", "x"], ["2025-01 P1", 100, "Kepmen ESDM 2 (OCR)", "x"], ["2025-01 P2", 110, "Kepmen ESDM 3 (OCR)", "x"]]:
        w.append(r)
    wb.save(tmp_path / "i.xlsx")
    s = D.industri("HBA & HMA", path=tmp_path / "i.xlsx")
    assert s.freq == "M" and s.data == {"2024-12": 120, "2025-01": 105} and s.sumber == "Kementerian ESDM"

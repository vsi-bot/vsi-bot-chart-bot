"""Hasil akhir: PDF (utama), HTML interaktif, dan SVG/PNG per grafik untuk disisipkan bot lain."""
import base64
import html
import json
from pathlib import Path

A = Path(__file__).parent
AS = A / "aset"
E = html.escape
W_MM, H_MM = 190.5, 275.2                       # sama dengan template Equity Research
KOTAK = (318, 236)                              # ukuran bidang grafik di PDF (px CSS), dua kolom


def _b64(p, mime):
    return f"data:{mime};base64,{base64.b64encode((AS / p).read_bytes()).decode()}"


def huruf(tambah=""):
    return "".join(f"@font-face{{font-family:VSI;src:url({_b64(f, 'font/ttf')});font-weight:{w}}}"
                   for f, w in (("selawk.ttf", "400"), ("selawksb.ttf", "600 700"))) + tambah


def _json(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def html_interaktif(isi: dict) -> str:
    en = isi["bahasa"] == "en"
    bagian = ""
    for b in isi["bagian"]:
        if not b["grafik"]:
            continue
        kartu = "".join(
            f'<article class="kartu" data-id="{E(g["id"])}"><header><div><h3>{E(g["judul"])}</h3><p>{E(g["subjudul"])}</p></div>'
            f'<div class="alat"></div></header><div class="bidang"></div><p class="baca">{E(g["bacaan"])}</p>'
            f'<p class="src">{E(g["sumber"])}{". " + E(g["catatan"]) if g["catatan"] else ""}</p></article>' for g in b["grafik"])
        bagian += f'<section><h2>{E(b["judul"])}</h2><div class="petak">{kartu}</div></section>'
    tombol = [(0, "All" if en else "Semua"), (2, "2Y" if en else "2 tahun"), (1, "1Y" if en else "1 tahun")]
    return f"""<!DOCTYPE html><html lang="{isi['bahasa']}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(isi['judul'])}</title><style id="huruf">{huruf()}</style><style>
*{{box-sizing:border-box}}body{{margin:0;background:#F6F6F6;color:#1F1F1F;font:14px/1.45 VSI,"Segoe UI",sans-serif}}
.kop{{background:#A30005 url({_b64('header.jpg', 'image/jpeg')}) center/cover;color:#fff;padding:20px 24px;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}}
.kop h1{{margin:0;font-size:22px;font-weight:600}}.kop img{{height:30px}}
#rentang{{position:sticky;top:0;z-index:2;background:#fff;border-bottom:1px solid #E3E3E3;padding:9px 24px;display:flex;gap:6px;align-items:center}}
#rentang span{{color:#595959;margin-right:6px}}button,select{{font:inherit;font-size:12.5px;color:#1F1F1F;background:#fff;border:1px solid #CFCFCF;border-radius:5px;padding:4px 10px;cursor:pointer}}
button:hover,select:hover{{border-color:#7F7F7F}}button[aria-pressed=true]{{background:#C00000;border-color:#C00000;color:#fff}}:focus-visible{{outline:2px solid #C00000;outline-offset:2px}}
main{{max-width:1240px;margin:0 auto;padding:8px 24px 40px}}h2{{font-size:18px;font-weight:600;color:#C00000;margin:26px 0 12px}}
.petak{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,480px),1fr));gap:16px}}.kartu{{background:#fff;border:1px solid #E3E3E3;border-radius:8px;padding:16px;min-width:0}}
.kartu header{{display:flex;justify-content:space-between;gap:10px;align-items:flex-start;flex-wrap:wrap;margin-bottom:10px}}h3{{margin:0;font-size:15px;font-weight:600}}header p{{margin:1px 0 0;color:#595959;font-size:12.5px;min-height:18px}}
.alat{{display:flex;gap:5px}}.bidang{{position:relative;height:270px;touch-action:pan-y}}.bidang>svg{{display:block;position:absolute;left:0;top:0}}.sorot{{pointer-events:none}}
.baca{{margin:12px 0 0;font-size:13px}}.src{{margin:6px 0 0;color:#595959;font-size:11.5px}}
.gulung{{height:100%;overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:12.5px;font-variant-numeric:tabular-nums}}th{{position:sticky;top:0;background:#fff;text-align:right;font-weight:600;border-bottom:1px solid #1F1F1F;padding:4px 8px}}td{{text-align:right;padding:3px 8px;border-bottom:1px solid #EDEDED}}th:first-child,td:first-child{{text-align:left}}
#tip{{position:fixed;z-index:9;pointer-events:none;background:#fff;border:1px solid #CFCFCF;border-radius:6px;box-shadow:0 3px 12px #0002;padding:8px 10px;font-size:12.5px;max-width:300px}}#tip[hidden]{{display:none}}#tip div{{display:flex;align-items:center;gap:7px;margin-top:3px}}#tip i{{width:9px;height:9px;border-radius:2px;flex:none}}#tip span{{color:#595959}}#tip em{{font-style:normal;font-weight:600;margin-left:auto;padding-left:12px;white-space:nowrap}}
@media(max-width:560px){{main,.kop,#rentang{{padding-left:14px;padding-right:14px}}}}
</style></head><body><div class="kop"><h1>{E(isi['judul'])}</h1><img src="{_b64('logo_vsi.png', 'image/png')}" alt="Victoria Sekuritas Indonesia"></div>
<div id="rentang"><span>{'Range' if en else 'Rentang'}</span>{''.join(f'<button data-n="{n}" aria-pressed="{str(n == 0).lower()}">{t}</button>' for n, t in tombol)}</div>
<main>{bagian}</main><div id="tip" hidden></div><script type="application/json" id="data">{_json(isi)}</script>
<script>{(A / 'mesin.js').read_text(encoding='utf-8')}</script><script>{(A / 'ui.js').read_text(encoding='utf-8')}</script></body></html>"""


def html_cetak(isi: dict, tanggal: str) -> str:
    """Halaman PDF: 2 x 2 grafik per halaman, kop dan kaki sama dengan template Equity Research."""
    mont = f"@font-face{{font-family:Mont;src:url({_b64('Montserrat.ttf', 'font/ttf')});font-weight:100 900}}"
    img = {k: _b64(f, m) for k, f, m in (("hdr", "header.jpg", "image/jpeg"), ("ftr", "footer.jpg", "image/jpeg"), ("logo", "logo_vsi.png", "image/png"))}
    hal, no = "", 0
    for b in isi["bagian"]:
        for i in range(0, len(b["grafik"]), 4):
            no += 1
            sel = "".join(
                f'<div class="sel"><h3>{E(g["judul"])}</h3><div class="sub">{E(g["subjudul"]) or "&nbsp;"}</div><div class="g" data-id="{E(g["id"])}"></div>'
                f'<p>{E(g["bacaan"])}</p><div class="src">{E(g["sumber"])}{". " + E(g["catatan"]) if g["catatan"] else ""}</div></div>' for g in b["grafik"][i:i + 4])
            hal += (f'<div class="hal"><img class="hdr" src="{img["hdr"]}"><img class="logo" src="{img["logo"]}"><div class="er">Equity Research</div><div class="dt">{E(tanggal)}</div>'
                    f'<h2>{E(b["judul"])}</h2><div class="petak">{sel}</div><img class="ftr" src="{img["ftr"]}"><div class="url">http://www.victoria-sekuritas.co.id</div><div class="pn">{no}</div></div>')
    return f"""<!DOCTYPE html><html lang="{isi['bahasa']}"><head><meta charset="utf-8"><title>{E(isi['judul'])}</title><style>{huruf(mont)}
@page{{size:{W_MM}mm {H_MM}mm;margin:0}}*{{box-sizing:border-box}}body{{margin:0;font-family:VSI,sans-serif;color:#1F1F1F;-webkit-print-color-adjust:exact}}
.hal{{position:relative;width:{W_MM}mm;height:{H_MM}mm;overflow:hidden;break-after:page}}.hal:last-child{{break-after:auto}}.hal>*{{position:absolute}}
.hdr{{left:0;top:0;width:{W_MM}mm;height:37.8mm}}.logo{{left:114.9mm;top:4.7mm;width:72.1mm;height:14.2mm}}
.er{{left:3.5mm;top:25.8mm;color:#fff;font:300 20pt/10.3mm Mont;letter-spacing:3pt}}.dt{{right:3.5mm;top:28.1mm;color:#fff;font:300 10.5pt/7.3mm Mont;letter-spacing:3pt}}
.ftr{{left:0;top:268.9mm;width:{W_MM}mm;height:6.3mm}}.url{{left:0;width:100%;top:269.3mm;text-align:center;color:#fff;font-size:7pt;line-height:5.6mm;letter-spacing:3pt}}.pn{{right:4mm;top:268.7mm;color:#fff;font-size:8pt;line-height:6.5mm}}
h2{{left:7.5mm;top:41.5mm;margin:0;font-size:14pt;font-weight:600;color:#C00000}}.petak{{left:7.5mm;top:51mm;width:175.5mm;display:grid;grid-template-columns:{KOTAK[0]}px {KOTAK[0]}px;justify-content:space-between;row-gap:5mm}}
.sel{{height:104.5mm;overflow:hidden}}h3{{margin:0;font-size:10pt;font-weight:600;line-height:1.25}}.sub{{font-size:8pt;color:#595959;margin:0 0 2mm}}.g{{height:{KOTAK[1]}px}}
.sel p{{margin:2.2mm 0 0;font-size:8pt;line-height:1.3}}.src{{margin-top:1.2mm;font-size:7pt;color:#595959;line-height:1.25}}</style></head><body>{hal}
<script type="application/json" id="data">{_json(isi)}</script><script>{(A / 'mesin.js').read_text(encoding='utf-8')}</script>
<script>document.fonts.ready.then(async()=>{{await Promise.all([document.fonts.load('400 9px VSI'),document.fonts.load('600 9px VSI')]);const D=JSON.parse(document.getElementById('data').textContent),L=[];
D.bagian.forEach(b=>b.grafik.forEach(g=>{{const e=document.querySelector('.g[data-id="'+g.id+'"]'),h=Mesin.svg(g,{KOTAK[0]},{KOTAK[1]});e.innerHTML=h.svg;const s=e.parentElement;
L.push({{id:g.id,judul:g.judul,dibuang:h.meta.dibuang,meluap:s.scrollHeight>s.clientHeight+1,label:h.meta.label}});}}));window.LAPORAN=L;}});</script></body></html>"""


def _peramban(p):
    return p.chromium.launch()


def tulis_pdf(isi, out: Path, tanggal: str) -> list[dict]:
    """Membuat PDF. Mengembalikan laporan tata letak per grafik (label terbuang / teks meluap)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = _peramban(p)
        pg = b.new_page()
        pg.set_content(html_cetak(isi, tanggal), wait_until="load")
        pg.wait_for_function("window.LAPORAN")
        lap = pg.evaluate("window.LAPORAN")
        pg.pdf(path=str(out), prefer_css_page_size=True, print_background=True)
        b.close()
    return lap


def tulis_gambar(isi, folder: Path, ukuran=(480, 270), skala=3) -> list[Path]:
    """Satu SVG dan satu PNG per grafik (tanpa judul), untuk PDF, Word, atau Discord dari bot lain."""
    from playwright.sync_api import sync_playwright
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    with sync_playwright() as p:
        b = _peramban(p)
        pg = b.new_page(device_scale_factor=skala, viewport={"width": ukuran[0] + 40, "height": ukuran[1] + 40})
        pg.set_content(f"<style>{huruf()}body{{margin:0;background:#fff}}</style><div id=g style='width:{ukuran[0]}px;height:{ukuran[1]}px'></div><script>{(A / 'mesin.js').read_text(encoding='utf-8')}</script>")
        pg.evaluate("Promise.all([document.fonts.load('400 9px VSI'),document.fonts.load('600 9px VSI')])")
        for bg in isi["bagian"]:
            for g in bg["grafik"]:
                s = pg.evaluate("([g,w,h])=>{const s=Mesin.svg(g,w,h).svg;document.getElementById('g').innerHTML=s;return s}", [g, *ukuran])
                f = folder / g["id"]
                f.with_suffix(".svg").write_text(s.replace(">", f"><style>{huruf()}</style>", 1), encoding="utf-8")
                pg.locator("#g").screenshot(path=str(f.with_suffix(".png")))
                out += [f.with_suffix(".svg"), f.with_suffix(".png")]
        b.close()
    return out

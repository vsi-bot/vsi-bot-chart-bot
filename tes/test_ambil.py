"""Klien Python diuji terhadap JembatanGrafik.gs yang asli, dijalankan Node dengan tiruan layanan Google."""
import base64
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

AKAR = Path(__file__).parents[1]
sys.path.insert(0, str(AKAR))
from grafik import ambil

TIRUAN = r"""
const fs=require('fs'),vm=require('vm');const S=JSON.parse(fs.readFileSync(0));
const GS='application/vnd.google-apps.spreadsheet';let no=0;const F={},D={};
const iter=a=>{let i=0;return{hasNext:()=>i<a.length,next:()=>a[i++]}};
const bl=(b,m,n)=>({getBytes:()=>b,m,n});
function file(n,m,b,par){const f={id:'f'+(++no),n,m,b,par,t:false,getId(){return this.id},getMimeType(){return m},isTrashed(){return this.t},setTrashed(v){this.t=v},getBlob(){return bl(b,m,n)},getLastUpdated(){return +this.id.slice(1)}};F[f.id]=f;return f}
function dir(n,par){const d={id:'d'+(++no),n,par,getId(){return this.id},isTrashed:()=>false,getUrl:()=>'url',getParents:()=>iter([D[par]]),getFoldersByName:q=>iter(Object.values(D).filter(x=>x.par===d.id&&x.n===q)),getFilesByName:q=>iter(Object.values(F).filter(x=>x.par===d.id&&x.n===q&&!x.t)),createFile:b=>file(b.n,b.m,b.getBytes(),d.id)};D[d.id]=d;return d}
const sis=dir('_Sistem'),em=dir('data',sis.id),ri=dir('data_riwayat',sis.id);
for(let i=0;i<(S.kembar?2:1);i++)file('Database Industri',GS,Buffer.from('PKindustri'));
file('Economic Outlook Data',GS,Buffer.from('PKmakro'));file('jisdor.csv','text/csv',Buffer.from('tanggal,mata_uang,kurs\n'));
file('ITMG.json','j',Buffer.from('{"periods":{"lama":1}}'),em.id);file('ITMG.json','j',Buffer.from('{"periods":{"baru":1}}'),em.id);
const P={};const c={console,JSON,Object,String,Math,Error,PropertiesService:{getScriptProperties:()=>({getProperty:k=>P[k]||null,setProperty:(k,v)=>{P[k]=v}})},
DriveApp:{getFilesByName:q=>iter(Object.values(F).filter(x=>x.n===q)),getFoldersByName:q=>iter(Object.values(D).filter(x=>x.n===q)),createFolder:n=>dir(n),getFolderById:i=>D[i],getFileById:i=>F[i]},
Utilities:{getUuid:()=>'a-b',base64Encode:b=>Buffer.from(b).toString('base64'),base64Decode:s=>Buffer.from(s,'base64'),newBlob:(b,m,n)=>bl(b,m,n)},
Logger:{log(){}},ScriptApp:{getOAuthToken:()=>'x'},LockService:{getScriptLock:()=>({waitLock(){},releaseLock(){}})},ContentService:{MimeType:{JSON:1},createTextOutput:t=>({setMimeType:()=>t})},
UrlFetchApp:{fetch:u=>{const f=F[/d\/(\w+)\/export/.exec(u)[1]];return{getResponseCode:()=>200,getBlob:()=>f.getBlob()}}}};
vm.createContext(c);vm.runInContext(fs.readFileSync(S.gs,'utf8'),c);
let galat=null;try{c.siapkan()}catch(e){galat=e.message}
const hasil=S.minta.map(q=>JSON.parse(c.doPost({postData:{contents:JSON.stringify(q)}})));
console.log(JSON.stringify({galat,hasil,isi:Object.values(F).filter(f=>f.par===P.HASIL).map(f=>[f.n,f.b.toString(),f.t])}));
"""


def gs(minta, kembar=False):
    r = subprocess.run(["node", "-e", TIRUAN], input=json.dumps({"gs": str(AKAR / "apps_script/JembatanGrafik.gs"), "minta": minta, "kembar": kembar}), capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


@pytest.fixture
def server(monkeypatch):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            b = json.dumps(gs([q])["hasil"][0]).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("GRAFIK_URL", f"http://127.0.0.1:{s.server_port}/exec")
    monkeypatch.setenv("GRAFIK_TOKEN", "abab")
    yield
    s.shutdown()


RESEP = {"bagian": [{"grafik": [{"seri": [{"sumber": "industri"}, {"sumber": "makro"}, {"sumber": "file", "file": "jisdor.csv"}, {"sumber": "rasio", "pembilang": {"sumber": "emiten", "ticker": "ITMG"}}]}]}]}


def test_unduh(server, tmp_path):
    (tmp_path / "ITMG_riwayat.json").write_text("basi")
    assert ambil.unduh(RESEP, tmp_path) == []
    assert {f.name for f in tmp_path.iterdir()} == {"industri.xlsx", "makro.xlsx", "jisdor.csv", "ITMG.json"}      # sisa lama ikut dibersihkan
    assert json.loads((tmp_path / "ITMG.json").read_text())["periods"] == {"baru": 1}


def test_token_salah_berhenti_dan_tidak_bocor(server, tmp_path, monkeypatch):
    monkeypatch.setenv("GRAFIK_TOKEN", "rahasia123")
    g = ambil.unduh(RESEP, tmp_path)
    assert len(g) == 1 and "rahasia123" not in g[0] and "http" not in g[0]


def test_batas_jembatan():
    t, d = {"token": "abab"}, base64.b64encode(b"A").decode()
    r = gs([{"token": "", "aksi": "ambil", "nama": "industri"}, {**t, "aksi": "hapus"}, {**t, "aksi": "ambil", "nama": "emiten", "kode": "../X"}, {**t, "aksi": "ambil", "nama": "HASIL"},
            {**t, "aksi": "simpan", "nama": "../a.pdf", "data": d}, {**t, "aksi": "simpan", "nama": "a.pdf", "data": d}, {**t, "aksi": "simpan", "nama": "a.pdf", "data": base64.b64encode(b"B").decode()}])
    assert [x["ok"] for x in r["hasil"]] == [False] * 5 + [True] * 2
    assert r["isi"] == [["a.pdf", "A", True], ["a.pdf", "B", False]]


def test_sumber_kembar_ditolak():
    assert "ditemukan 2" in gs([], kembar=True)["galat"]

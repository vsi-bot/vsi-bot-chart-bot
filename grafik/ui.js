/* Lapisan interaktif: sorot + keterangan, rentang waktu, ganti jenis, tabel, unduh. */
(function () {
  'use strict';
  const M = window.Mesin, DATA = JSON.parse(document.getElementById('data').textContent), BHS = DATA.bahasa;
  const K = BHS === 'en' ? { asli: 'Original', garis: 'Line', batang: 'Bar', area: 'Area', tumpuk: 'Stacked', donat: 'Donut', peringkat: 'Ranking', tangga: 'Step', tabel: 'Table', grafik: 'Chart', semua: 'All', periode: 'Period' }
    : { asli: 'Asli', garis: 'Garis', batang: 'Batang', area: 'Area', tumpuk: 'Tumpuk', donat: 'Donat', peringkat: 'Peringkat', tangga: 'Tangga', tabel: 'Tabel', grafik: 'Grafik', semua: 'Semua', periode: 'Periode' };
  const semua = {}; DATA.bagian.forEach(b => b.grafik.forEach(g => { semua[g.id] = g; }));
  const tip = document.getElementById('tip'), state = {};
  let rentang = 0;                                       // jumlah tahun terakhir; 0 = semua
  function potong(g) {
    const s = state[g.id], o = { ...g, seri: g.seri.map(q => ({ ...q })) };
    if (rentang && g.freq && g.x.length) {
      const akhir = g.x[g.x.length - 1], n = { M: 12, K: 4, T: 1 }[g.freq];
      let i0;
      if (g.freq === 'H') { const t = new Date(akhir + 'T00:00:00Z'); t.setUTCFullYear(t.getUTCFullYear() - rentang); const b = t.toISOString().slice(0, 10); i0 = g.x.findIndex(k => k >= b); }
      else i0 = Math.max(0, g.x.length - rentang * n - 1);
      if (g.jenis !== 'sebar') { o.x = g.x.slice(i0); o.seri.forEach(q => { q.nilai = q.nilai.slice(i0); }); }
    }
    if (s.jenis && s.jenis !== 'asli') { o.jenis = s.jenis; o.seri.forEach(q => { q.jenis = s.jenis; }); }
    return o;
  }
  function gambar(id) {
    const g = semua[id], kotak = document.querySelector(`[data-id="${id}"] .bidang`), s = state[id];
    if (s.tabel) { kotak.innerHTML = tabel(potong(g)); return; }
    const W = Math.max(280, kotak.clientWidth), H = 270, h = M.svg(potong(g), W, H);
    s.meta = h.meta; kotak.innerHTML = h.svg + '<svg class="sorot" width="' + W + '" height="' + H + '"></svg>';
  }
  function baris(g) {
    const d = g.seri.map(q => q.desimal ?? M.desimal(q.nilai, q.satuan));
    const kunci = g.kategori || g.x;
    return { kepala: [K.periode].concat(g.seri.map(q => q.nama + (q.satuan ? ` (${q.satuan})` : ''))), isi: kunci.map((k, i) => ({ k: g.kategori || !g.freq ? k : M.periode(k, g.freq, BHS, true), mentah: k, v: g.seri.map(q => q.nilai[i]), t: g.seri.map((q, j) => M.angka(q.nilai[i], d[j], BHS)) })) };
  }
  function tabel(g) {
    const b = baris(g);
    if (g.kategori) b.kepala[0] = '';
    const isi = g.kategori ? b.isi : b.isi.slice().reverse();
    return `<div class="gulung" tabindex="0"><table><thead><tr>${b.kepala.map(h => `<th>${M.esc(h)}</th>`).join('')}</tr></thead><tbody>${isi.map(r => `<tr><td>${M.esc(r.k)}</td>${r.t.map(t => `<td>${t}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  }
  function sembunyi() { tip.hidden = true; document.querySelectorAll('.sorot').forEach(s => { s.innerHTML = ''; }); }
  function tampil(ev, kotak, id) {
    const m = state[id].meta; if (!m || state[id].tabel) return;
    const r = kotak.getBoundingClientRect(), x = ev.clientX - r.left, y = ev.clientY - r.top, so = kotak.querySelector('.sorot');
    let d = null, s = '';
    if (m.tipe === 'waktu') { let i = 0, a = 1e9; m.x.forEach((q, j) => { const z = Math.abs(q - x); if (z < a) { a = z; i = j; } }); d = m.baca(i); s = `<path d="M${m.x[i]} ${m.y0}V${m.y1}" stroke="#7F7F7F" stroke-width="1"/>` + d.isi.filter(q => q.y != null).map(q => `<circle cx="${m.x[i]}" cy="${q.y}" r="4.5" fill="${q.warna}" stroke="#fff" stroke-width="2"/>`).join(''); }
    else if (m.tipe === 'baris') d = m.baris.find(q => y >= q.y0 && y < q.y1);
    else if (m.tipe === 'kolom') d = m.kolom.find(q => x >= q.x0 && x < q.x1);
    else if (m.tipe === 'titik') { let a = 26 * 26; m.titik.forEach(q => { const z = (q.x - x) ** 2 + (q.y - y) ** 2; if (z < a) { a = z; d = q; } }); if (d) s = `<circle cx="${d.x}" cy="${d.y}" r="7" fill="none" stroke="#1F1F1F" stroke-width="1.5"/>`; }
    else if (m.tipe === 'donat') { const R = Math.hypot(x - m.cx, y - m.cy); let t = Math.atan2(y - m.cy, x - m.cx); if (t < -Math.PI / 2) t += 2 * Math.PI; if (R <= m.R + 4 && R >= m.r - 4) d = m.juring.find(q => t >= q.a && t < q.b); }
    if (!d) return sembunyi();
    document.querySelectorAll('.sorot').forEach(q => { if (q !== so) q.innerHTML = ''; }); so.innerHTML = s;
    tip.innerHTML = `<b>${M.esc(d.kepala)}</b>` + d.isi.map(q => `<div><i style="background:${q.warna || 'transparent'}"></i><span>${M.esc(q.nama)}</span><em>${M.esc(q.v)}${q.satuan === '%' && q.v !== '–' ? '%' : ''}</em></div>`).join('');
    tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(6, ev.clientX + 16 + w > innerWidth ? ev.clientX - w - 14 : ev.clientX + 14) + 'px';
    tip.style.top = Math.max(6, Math.min(innerHeight - h - 6, ev.clientY - h / 2)) + 'px';
  }
  function unduh(nama, blob) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = nama; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }
  function csv(g) {
    const b = baris(g), q = t => /[",\n]/.test(t) ? '"' + String(t).replace(/"/g, '""') + '"' : t;
    unduh(g.id + '.csv', new Blob(['\ufeff' + [b.kepala.map(q).join(',')].concat(b.isi.map(r => [q(r.mentah)].concat(r.v.map(v => v ?? '')).join(','))).join('\n')], { type: 'text/csv' }));
  }
  function png(g) {
    const W = 720, H = 400, h = M.svg(potong(g), W - 40, H - 100), isi = h.svg.replace('<svg ', '<svg x="20" y="58" '), gaya = document.getElementById('huruf').textContent;
    const s = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" font-family="VSI, 'Segoe UI', sans-serif"><style>${gaya}</style><rect width="100%" height="100%" fill="#fff"/><text x="20" y="28" font-size="16" font-weight="600" fill="#1F1F1F">${M.esc(g.judul)}</text><text x="20" y="45" font-size="11" fill="#595959">${M.esc(g.subjudul || '')}</text>${isi}<text x="20" y="${H - 14}" font-size="10" fill="#595959">${M.esc(g.sumber || '')}</text></svg>`;
    const im = new Image(); im.onload = () => setTimeout(() => { const c = document.createElement('canvas'); c.width = W * 3; c.height = H * 3; const x = c.getContext('2d'); x.scale(3, 3); x.drawImage(im, 0, 0); c.toBlob(b => unduh(g.id + '.png', b)); }, 150);
    im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(s);
  }
  document.querySelectorAll('.kartu').forEach(el => {
    const id = el.dataset.id, g = semua[id]; state[id] = { jenis: 'asli' };
    const alt = g.alternatif || [], nav = el.querySelector('.alat');
    nav.innerHTML = (alt.length > 1 ? `<select aria-label="${BHS === 'en' ? 'Chart type' : 'Jenis grafik'}">${(alt.includes('asli') ? alt : alt.slice().sort((a, b) => (b === g.jenis) - (a === g.jenis))).map(j => `<option value="${j === g.jenis ? 'asli' : j}">${K[j]}</option>`).join('')}</select>` : '') + `<button data-a="tabel" aria-pressed="false">${K.tabel}</button><button data-a="png">PNG</button><button data-a="csv">CSV</button>`;
    const sl = nav.querySelector('select'); if (sl) sl.onchange = () => { state[id].jenis = sl.value; gambar(id); };
    nav.onclick = e => { const a = e.target.dataset.a; if (a === 'tabel') { state[id].tabel = !state[id].tabel; e.target.setAttribute('aria-pressed', state[id].tabel); gambar(id); } else if (a === 'csv') csv(g); else if (a === 'png') png(g); };
    const b = el.querySelector('.bidang'); b.onpointermove = e => tampil(e, b, id); b.onpointerdown = e => tampil(e, b, id); b.onpointerleave = sembunyi;
  });
  const semuaGambar = () => Object.keys(state).forEach(gambar);
  document.getElementById('rentang').onclick = e => { if (e.target.dataset.n == null) return; rentang = +e.target.dataset.n; document.querySelectorAll('#rentang button').forEach(b => b.setAttribute('aria-pressed', b === e.target)); document.querySelectorAll('.kartu').forEach(k => { k.querySelector('.baca').hidden = rentang && semua[k.dataset.id].freq && semua[k.dataset.id].jenis !== 'sebar'; }); semuaGambar(); };
  let w0 = innerWidth; addEventListener('resize', () => { if (innerWidth !== w0) { w0 = innerWidth; sembunyi(); semuaGambar(); } });
  addEventListener('scroll', sembunyi, { passive: true });
  document.fonts.ready.then(() => { semuaGambar(); document.documentElement.dataset.siap = '1'; });
})();

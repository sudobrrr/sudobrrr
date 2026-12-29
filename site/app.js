/* sudobrrr — live browser-rendered binary ASCII portrait + GitHub proof. No libraries. */
(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const MONO = 'Consolas,"Cascadia Mono","SFMono-Regular",Menlo,"Liberation Mono",monospace';
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = n => Number(n || 0).toLocaleString('en-US');
  const QP = new URLSearchParams(location.search);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches || QP.has('still');

  /* ---------------------------------------------------------------- theme */
  const html = document.documentElement;
  const setTheme = t => { html.dataset.theme = t; $('#theme').textContent = t === 'dark' ? 'light' : 'dark'; };
  setTheme(QP.get('theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
  $('#theme').addEventListener('click', () => setTheme(html.dataset.theme === 'dark' ? 'light' : 'dark'));

  /* ---------------------------------------------------------------- state */
  const S = { cols: 128, rows: 65, dither: 'fs', motion: !reduced, prep: null, q: null, base: null, swap: null, revealStart: 0, pointerX: null, glitchUntil: 0, glitchSeed: 0 };
  const cv = $('#cv'), ctx = cv.getContext('2d');
  const DITHER_NAMES = { fs: 'Floyd–Steinberg', atkinson: 'Atkinson', bayer: 'Ordered 4×4', threshold: 'Threshold' };

  /* ------------------------------------------------- image prep (full res) */
  function gaussian(src, w, h, sigma) {
    const r = Math.ceil(sigma * 3), k = []; let sum = 0;
    for (let i = -r; i <= r; i++) { const v = Math.exp(-(i * i) / (2 * sigma * sigma)); k.push(v); sum += v; }
    for (let i = 0; i < k.length; i++) k[i] /= sum;
    const tmp = new Float32Array(w * h), out = new Float32Array(w * h);
    for (let y = 0; y < h; y++) { const row = y * w; for (let x = 0; x < w; x++) { let s = 0; for (let i = -r; i <= r; i++) s += src[row + clamp(x + i, 0, w - 1)] * k[i + r]; tmp[row + x] = s; } }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let s = 0; for (let i = -r; i <= r; i++) s += tmp[clamp(y + i, 0, h - 1) * w + x] * k[i + r]; out[y * w + x] = s; }
    return out;
  }

  function prepare(img) {
    const maxSide = 460, iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height;
    const sc = Math.min(1, maxSide / Math.max(iw, ih));
    const w = Math.max(8, Math.round(iw * sc)), h = Math.max(8, Math.round(ih * sc));
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, w, h);
    const d = x.getImageData(0, 0, w, h).data, g = new Float32Array(w * h);
    for (let i = 0; i < w * h; i++) g[i] = 0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2];
    const b = gaussian(g, w, h, 3.0), sharp = new Float32Array(w * h);
    for (let i = 0; i < w * h; i++) sharp[i] = clamp(g[i] + 1.7 * (g[i] - b[i]), 0, 255);
    // autocontrast with 0.5% cutoff at each end
    const hist = new Uint32Array(256); for (let i = 0; i < w * h; i++) hist[Math.round(sharp[i])]++;
    const cut = Math.floor(w * h * 0.005); let lo = 0, hi = 255, acc = 0;
    for (let i = 0; i < 256; i++) { acc += hist[i]; if (acc > cut) { lo = i; break; } }
    acc = 0; for (let i = 255; i >= 0; i--) { acc += hist[i]; if (acc > cut) { hi = i; break; } }
    if (hi <= lo) hi = lo + 1;
    const out = new Float32Array(w * h), inv = 1 / (hi - lo);
    for (let i = 0; i < w * h; i++) out[i] = clamp((sharp[i] - lo) * inv, 0, 1);
    return { w, h, cells: out };
  }

  function downsample(p, cols, rows) {
    const { w, h, cells } = p, out = new Float32Array(cols * rows);
    for (let r = 0; r < rows; r++) {
      const y0 = r * h / rows, y1 = (r + 1) * h / rows;
      for (let c = 0; c < cols; c++) {
        const x0 = c * w / cols, x1 = (c + 1) * w / cols;
        let sum = 0, wt = 0;
        for (let y = Math.floor(y0); y < Math.ceil(y1); y++) {
          const wy = Math.min(y + 1, y1) - Math.max(y, y0); if (wy <= 0) continue;
          for (let x = Math.floor(x0); x < Math.ceil(x1); x++) {
            const wx = Math.min(x + 1, x1) - Math.max(x, x0); if (wx <= 0) continue;
            const ww = wx * wy; sum += cells[y * w + x] * ww; wt += ww;
          }
        }
        out[r * cols + c] = wt ? sum / wt : 0;
      }
    }
    return out;
  }

  function dither(a, cols, rows, algo) {
    const q = new Uint8Array(cols * rows);
    if (algo === 'fs' || algo === 'atkinson') {
      const b = Float32Array.from(a);
      for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
        const i = y * cols + x, old = b[i], nv = clamp(Math.round(old * 2) / 2, 0, 1), err = old - nv;
        q[i] = Math.round(nv * 2);
        if (algo === 'fs') {
          if (x + 1 < cols) b[i + 1] += err * 7 / 16;
          if (y + 1 < rows) { if (x > 0) b[i + cols - 1] += err * 3 / 16; b[i + cols] += err * 5 / 16; if (x + 1 < cols) b[i + cols + 1] += err * 1 / 16; }
        } else {
          const e = err / 8;
          if (x + 1 < cols) b[i + 1] += e; if (x + 2 < cols) b[i + 2] += e;
          if (y + 1 < rows) { if (x > 0) b[i + cols - 1] += e; b[i + cols] += e; if (x + 1 < cols) b[i + cols + 1] += e; }
          if (y + 2 < rows) b[i + 2 * cols] += e;
        }
      }
    } else if (algo === 'bayer') {
      const M = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
      for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
        const i = y * cols + x, t = (M[(y & 3) * 4 + (x & 3)] + 0.5) / 16 - 0.5;
        q[i] = Math.round(clamp(a[i] * 2 + t * 0.9, 0, 2));
      }
    } else {
      for (let i = 0; i < a.length; i++) q[i] = Math.round(clamp(a[i], 0, 1) * 2);
    }
    return q;
  }

  function layerSize() {
    // internal resolution: displayed cell size x device scale (at least 2x for crisp glyphs)
    const dpr = Math.max(2, window.devicePixelRatio || 1);
    const cssW = Math.max(240, wrap.clientWidth || 400);
    const cwd = cssW / S.cols, chd = cwd * 2.0;
    return { W: Math.max(1, Math.round(S.cols * cwd * dpr)), H: Math.max(1, Math.round(S.rows * chd * dpr)) };
  }

  function makeLayer(q, cols, rows, swapped, W, H) {
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const x = c.getContext('2d');
    const cwd = W / cols, chd = H / rows;
    x.fillStyle = '#0b0b0a'; x.fillRect(0, 0, W, H);
    x.font = '400 ' + Math.max(5, Math.round(chd * 0.9)) + 'px ' + MONO; x.textAlign = 'center'; x.textBaseline = 'middle';
    for (let r = 0; r < rows; r++) for (let col = 0; col < cols; col++) {
      const v = q[r * cols + col]; if (!v) continue;
      const isLight = v === 2;
      const ch = swapped ? (isLight ? '1' : '0') : (isLight ? '0' : '1');
      const color = swapped ? (isLight ? '#dcd8cf' : '#c9c4ba') : (isLight ? '#f2f0e8' : '#8f8b81');
      x.fillStyle = color; x.fillText(ch, (col + 0.5) * cwd, (r + 0.5) * chd + chd * 0.04);
    }
    return c;
  }

  /* ---------------------------------------------------------------- render */
  function compute() {
    if (!S.prep) return;
    const t0 = performance.now();
    const small = downsample(S.prep, S.cols, S.rows);
    S.q = dither(small, S.cols, S.rows, S.dither);
    relayout();
    S.revealStart = performance.now();
    $('#dims').textContent = S.cols + ' × ' + S.rows + ' · 0/1';
    $('#status').textContent = S.cols + '×' + S.rows + ' · ' + DITHER_NAMES[S.dither] + ' · ' + (performance.now() - t0).toFixed(1) + ' ms';
    if (S.motion) kick(); else drawStatic();
  }

  function relayout() {
    if (!S.q) return;
    const { W, H } = layerSize();
    cv.width = W; cv.height = H;
    S.base = makeLayer(S.q, S.cols, S.rows, false, W, H);
    S.swap = makeLayer(S.q, S.cols, S.rows, true, W, H);
    if (!S.motion) drawStatic(); else if (S.revealStart === 0) { S.revealStart = performance.now(); kick(); }
  }

  function drawStatic() {
    if (!S.base) return;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(S.base, 0, 0);
  }

  function drawFrame(now) {
    if (!S.base) return;
    const W = cv.width, H = cv.height, cols = S.cols, rows = S.rows;
    const cwd = W / cols, chd = H / rows;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    const elapsed = (now - S.revealStart) / 1000;
    if (elapsed < 1.5 && S.motion) {
      // column cascade reveal
      ctx.fillStyle = '#0b0b0a'; ctx.fillRect(0, 0, W, H);
      ctx.font = '400 ' + Math.max(5, Math.round(chd * 0.9)) + 'px ' + MONO; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      for (let c = 0; c < cols; c++) {
        const cs = 0.08 + (c / cols) * 0.85, p = clamp((elapsed - cs) / 0.55, 0, 1);
        if (p <= 0) continue;
        const hpx = Math.max(1, Math.round(rows * chd * p));
        const sx = Math.round(c * cwd), sw = Math.max(1, Math.round((c + 1) * cwd) - sx);
        ctx.drawImage(S.base, sx, 0, sw, hpx, sx, 0, sw, hpx);
        if (p < 1) {
          const fr = Math.min(rows - 1, Math.floor(p * rows));
          ctx.fillStyle = '#f2f0e8';
          ctx.fillText(((c * 7 + fr * 13 + Math.floor(now / 80)) % 2) ? '0' : '1', (c + 0.5) * cwd, (fr + 0.5) * chd + chd * 0.04);
        }
      }
    } else {
      drawStatic();
      if (S.motion) {
        // diagonal shimmer band: swapped layer clipped behind a rotated slit
        const bw = Math.max(60, W * 0.13);
        let bx;
        if (S.pointerX !== null) bx = S.pointerX;
        else { const range = W + bw * 2; bx = ((now * 0.065) % range) - bw; }
        const cx = W / 2, cy = H / 2;
        ctx.save();
        ctx.translate(cx, cy); ctx.rotate(20 * Math.PI / 180);
        ctx.beginPath(); ctx.rect(bx - cx - bw / 2, -H, bw, 2 * H); ctx.clip();
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.drawImage(S.swap, 0, 0);
        ctx.restore();
      }
    }
    // glitch slices
    if (S.glitchUntil > now) {
      const k = Math.floor((now - S.glitchSeed) / 45); let seed = (S.glitchSeed + k * 131) >>> 0;
      const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
      for (let i = 0; i < 4; i++) {
        const sy = Math.round(Math.floor(rnd() * rows) * chd), sh = Math.round(chd * (1 + Math.floor(rnd() * 3)));
        const dx = Math.round((rnd() < 0.5 ? -1 : 1) * Math.min(W * 0.08, cwd * (2 + Math.floor(rnd() * 5))));
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.drawImage(S.base, 0, sy, W, sh, dx, sy, W, sh);
        if (dx > 0) ctx.drawImage(S.base, W - dx, sy, dx, sh, 0, sy, dx, sh);
        else if (dx < 0) ctx.drawImage(S.base, 0, sy, -dx, sh, W + dx, sy, -dx, sh);
      }
    }
  }

  let rafId = 0, wasGlitching = false;
  function kick() { if (!rafId) rafId = requestAnimationFrame(tick); }
  function tick(now) {
    rafId = 0;
    if (!S.prep) return;
    if (S.glitchUntil > now) { drawFrame(now); wasGlitching = true; kick(); return; }
    if (wasGlitching) { wasGlitching = false; if (!S.motion) { drawStatic(); return; } }
    if (!S.motion) return;
    drawFrame(now);
    kick();
  }

  function triggerGlitch() {
    S.glitchSeed = (Math.random() * 1e9) | 0;
    S.glitchUntil = performance.now() + 240;
    kick();
  }

  /* ---------------------------------------------------------------- controls */
  document.querySelectorAll('[data-size]').forEach(b => b.addEventListener('click', () => {
    const [c, r] = b.dataset.size.split('x').map(Number);
    S.cols = c; S.rows = r;
    document.querySelectorAll('[data-size]').forEach(x => { const on = x === b; x.classList.toggle('on', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    compute();
  }));
  document.querySelectorAll('[data-dither]').forEach(b => b.addEventListener('click', () => {
    S.dither = b.dataset.dither;
    document.querySelectorAll('[data-dither]').forEach(x => { const on = x === b; x.classList.toggle('on', on); x.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    compute();
  }));
  const motionBtn = $('#motion');
  function syncMotionBtn() {
    motionBtn.classList.toggle('on', S.motion);
    motionBtn.setAttribute('aria-pressed', S.motion ? 'true' : 'false');
    motionBtn.textContent = S.motion ? 'shimmer on' : 'motion off';
  }
  syncMotionBtn();
  motionBtn.addEventListener('click', () => {
    S.motion = !S.motion;
    syncMotionBtn();
    if (S.motion) { S.revealStart = performance.now() - 2000; kick(); }
    else { drawStatic(); }
  });
  $('#glitch').addEventListener('click', triggerGlitch);
  cv.addEventListener('pointermove', e => { const r = cv.getBoundingClientRect(); S.pointerX = (e.clientX - r.left) / r.width * cv.width; });
  cv.addEventListener('pointerleave', () => { S.pointerX = null; });
  cv.addEventListener('click', triggerGlitch);

  /* ---------------------------------------------------------------- data */
  function fmtDate(iso) {
    const d = new Date(iso || '');
    if (isNaN(d)) return iso || '';
    return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC' });
  }

  function renderData(d) {
    const st = d.stats || {};
    $('#snap').textContent = fmtDate(d.generated_at);
    const stats = [
      { n: fmt(st.contributions), l: 'CONTRIBUTIONS', s: 'this year: ' + fmt(st.contributions_this_year) },
      { n: fmt(st.commits), l: 'COMMITS', s: 'search-indexed, deduped' },
      { n: fmt(st.prs), l: 'PULL REQUESTS', s: (st.merged || 0) + ' merged · ' + (st.upstream_merged || 0) + ' upstream' },
      { n: fmt(st.repos), l: 'PUBLIC REPOS', s: (st.original_repos || 0) + ' original' }
    ];
    $('#stats').innerHTML = stats.map(x => '<div class="stat"><b>' + esc(x.n) + '</b><span>' + esc(x.l) + '</span><small>' + esc(x.s) + '</small></div>').join('');
    $('#subline').textContent = (st.prs || 0) + ' PRs raised · ' + (st.merged || 0) + ' merged · ' + (st.upstream_merged || 0) + ' merged upstream in raspberrypi/linux · ' + (st.open || 0) + ' open · ' + (st.issues || 0) + ' issues';
    const years = d.years || [], max = Math.max(1, ...years.map(y => y[1]));
    $('#yrange').textContent = years.length ? years[0][0] + '—' + years[years.length - 1][0] : '';
    $('#ytot').textContent = fmt(st.contributions) + ' TOTAL';
    $('#bars').innerHTML = years.map((y, i) => {
      const now = i === years.length - 1, h = y[1] === 0 ? 2 : Math.max(3, Math.round(y[1] / max * 30));
      return '<div class="col' + (now ? ' now' : '') + (y[1] === 0 ? ' zero' : '') + '" title="' + esc(y[0]) + ': ' + fmt(y[1]) + ' contributions"><i style="height:' + h + 'px"></i><em>' + esc(String(y[0]).slice(-2)) + '</em></div>';
    }).join('');
    const peak = years.reduce((a, b) => (b[1] > a[1] ? b : a), years[0] || ['', 0]);
    const last = years[years.length - 1] || ['', 0];
    $('#chartnote').innerHTML = 'PEAK / <b>' + esc(peak[0]) + ' — ' + fmt(peak[1]) + '</b><br>' + esc(last[0]) + ' — ' + fmt(last[1]);
    const pins = d.pinned || [];
    $('#pincount').textContent = String(pins.length).padStart(2, '0');
    $('#pinned').innerHTML = pins.map(p => {
      const name = p.repo || '', parts = name.split('/'), owner = parts.length > 1 ? parts[0] + '/' : '', repo = parts[parts.length - 1];
      let url = p.url || ('https://github.com/' + name);
      if (name === 'raspberrypi/linux') url = 'https://github.com/raspberrypi/linux/pulls?q=is%3Apr+author%3Asudobrrr';
      else if (p.open_pr && p.open_pr.url) url = p.open_pr.url;
      return '<a class="pin" href="' + esc(url) + '" target="_blank" rel="noopener"><span class="nm"><span class="own">' + esc(owner) + '</span><span class="repo">' + esc(repo) + '</span></span><span class="note">' + esc(p.note || p.lang || '') + '</span></a>';
    }).join('');
    const orgs = d.orgs || [];
    $('#orgs').innerHTML = orgs.length ? orgs.map(o => '<a class="org" href="https://github.com/' + encodeURIComponent(o) + '" target="_blank" rel="noopener">@' + esc(o) + '</a>').join('') : '<span style="font:10px var(--mono);color:var(--mid)">no organisation PRs found</span>';
    const stack = d.stack || [];
    $('#stack').innerHTML = stack.map(row => {
      const links = (row.repos || []).map(r => {
        const full = r.includes('/') ? r : ((d.login || 'sudobrrr') + '/' + r);
        return '<a href="https://github.com/' + esc(full) + '" target="_blank" rel="noopener">' + esc(r) + '</a>';
      }).join('<span class="sep">·</span>');
      return '<div class="srow"><span>' + esc(row.layer || '') + '</span><span>' + links + '</span></div>';
    }).join('');
    $('#fine').textContent = 'Snapshot ' + (d.generated_at || '') + '. Contributions include commits, PRs, issues and reviews; commits are unique search-indexed commits on default branches.';
  }

  function loadData() {
    fetch('data.json?t=' + Date.now(), { cache: 'no-store' })
      .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(d => { renderData(d); const b = $('#reload'); b.textContent = 'data reloaded'; setTimeout(() => { b.textContent = 'reload data'; }, 1400); })
      .catch(() => { $('#snap').textContent = 'data.json unavailable'; });
  }
  $('#reload').addEventListener('click', loadData);
  loadData();

  /* ---------------------------------------------------------------- boot */
  const wrap = document.querySelector('.canvas-wrap');
  let rzT = 0;
  window.addEventListener('resize', () => {
    clearTimeout(rzT);
    rzT = setTimeout(() => {
      if (!S.q) return;
      relayout();
      if (S.motion) { S.revealStart = performance.now() - 2000; kick(); } else drawStatic();
    }, 140);
  });
  function loading(msg) {
    const { W, H } = layerSize();
    cv.width = W; cv.height = H;
    ctx.fillStyle = '#0b0b0a'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#9a958c'; ctx.font = '500 14px ' + MONO; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(msg, W / 2, H / 2);
  }
  loading('LOADING AVATAR…');
  const img = new Image();
  img.onload = () => {
    try { S.prep = prepare(img); compute(); }
    catch (e) { loading('RENDER FAILED'); $('#status').textContent = 'render failed: ' + e.message; }
  };
  img.onerror = () => { loading('AVATAR.PNG MISSING'); $('#status').textContent = 'avatar.png not found'; };
  img.src = 'avatar.png';
})();

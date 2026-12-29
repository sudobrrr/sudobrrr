/* sudobrrr — live profile card. The ASCII portrait (128x65, Floyd–Steinberg) is
   drawn in the browser from the live GitHub avatar; numbers and lists come from
   data.json, refreshed every 24 hours by GitHub Actions. No external libraries. */
(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const MONO = 'Consolas,"Cascadia Mono","SFMono-Regular",Menlo,"Liberation Mono",monospace';
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = n => Number(n || 0).toLocaleString('en-US');
  const COLS = 128, ROWS = 65;
  const QP = new URLSearchParams(location.search);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches || QP.has('still');
  const DBG_T = QP.has('t') ? parseFloat(QP.get('t')) : null;

  const cv = $('#cv'), ctx = cv.getContext('2d');
  const wrap = document.querySelector('.canvas-wrap');
  const S = { motion: !reduced, q: null, prep: null, base: null, swap: null, revealStart: 0, pointerX: null, glitchUntil: 0, glitchSeed: 0, nextGlitch: 0 };

  // falling binary streams drawn over the portrait
  const RAIN = (() => {
    const out = []; let seed = 0x9e3779b9;
    const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
    for (let i = 0; i < 18; i++) out.push({
      col: Math.floor(rnd() * COLS), speed: 8 + rnd() * 16, offset: rnd() * 160,
      len: 5 + Math.floor(rnd() * 10), seed: Math.floor(rnd() * 1e9)
    });
    return out;
  })();

  /* ------------------------------------------------------- image processing */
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
    const hist = new Uint32Array(256); for (let i = 0; i < w * h; i++) hist[Math.round(sharp[i])]++;
    const cut = Math.floor(w * h * 0.005); let lo = 0, hi = 255, acc = 0;
    for (let i = 0; i < 256; i++) { acc += hist[i]; if (acc > cut) { lo = i; break; } }
    acc = 0; for (let i = 255; i >= 0; i--) { acc += hist[i]; if (acc > cut) { hi = i; break; } }
    if (hi <= lo) hi = lo + 1;
    const out = new Float32Array(w * h), inv = 1 / (hi - lo);
    for (let i = 0; i < w * h; i++) out[i] = clamp((sharp[i] - lo) * inv, 0, 1);
    return { w, h, cells: out };
  }

  function downsample(p) {
    const { w, h, cells } = p, out = new Float32Array(COLS * ROWS);
    for (let r = 0; r < ROWS; r++) {
      const y0 = r * h / ROWS, y1 = (r + 1) * h / ROWS;
      for (let c = 0; c < COLS; c++) {
        const x0 = c * w / COLS, x1 = (c + 1) * w / COLS;
        let sum = 0, wt = 0;
        for (let y = Math.floor(y0); y < Math.ceil(y1); y++) {
          const wy = Math.min(y + 1, y1) - Math.max(y, y0); if (wy <= 0) continue;
          for (let x = Math.floor(x0); x < Math.ceil(x1); x++) {
            const wx = Math.min(x + 1, x1) - Math.max(x, x0); if (wx <= 0) continue;
            const ww = wx * wy; sum += cells[y * w + x] * ww; wt += ww;
          }
        }
        out[r * COLS + c] = wt ? sum / wt : 0;
      }
    }
    return out;
  }

  function floydSteinberg(a) {
    const b = Float32Array.from(a), out = new Uint8Array(COLS * ROWS);
    for (let y = 0; y < ROWS; y++) for (let x = 0; x < COLS; x++) {
      const i = y * COLS + x, old = b[i], nv = clamp(Math.round(old * 2) / 2, 0, 1), err = old - nv;
      out[i] = Math.round(nv * 2); // 0 blank, 1 grey '1', 2 white '0'
      if (x + 1 < COLS) b[i + 1] += err * 7 / 16;
      if (y + 1 < ROWS) {
        if (x > 0) b[i + COLS - 1] += err * 3 / 16;
        b[i + COLS] += err * 5 / 16;
        if (x + 1 < COLS) b[i + COLS + 1] += err * 1 / 16;
      }
    }
    return out;
  }

  /* ------------------------------------------------------------ ASCII layers */
  function makeLayer(q, W, H, swapped) {
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const x = c.getContext('2d'), cwd = W / COLS, chd = H / ROWS;
    x.fillStyle = '#0b0b0a'; x.fillRect(0, 0, W, H);
    x.font = '400 ' + Math.max(5, Math.round(chd * 0.9)) + 'px ' + MONO;
    x.textAlign = 'center'; x.textBaseline = 'middle';
    for (let r = 0; r < ROWS; r++) for (let col = 0; col < COLS; col++) {
      const v = q[r * COLS + col]; if (!v) continue;
      const light = v === 2;
      let ch, color;
      if (!swapped) { ch = light ? '0' : '1'; color = light ? '#f2f0e8' : '#8f8b81'; }
      else { ch = light ? '1' : '0'; color = light ? '#dcd8cf' : '#c9c4ba'; }
      x.fillStyle = color; x.fillText(ch, (col + 0.5) * cwd, (r + 0.5) * chd + chd * 0.04);
    }
    return c;
  }

  function layerSize() {
    const dpr = Math.max(2, window.devicePixelRatio || 1);
    const cssW = Math.max(240, wrap.clientWidth || 440);
    const cwd = cssW / COLS, chd = cwd * 2.0;
    return { W: Math.max(1, Math.round(COLS * cwd * dpr)), H: Math.max(1, Math.round(ROWS * chd * dpr)) };
  }

  function layout() {
    if (!S.q) return;
    const { W, H } = layerSize();
    cv.width = W; cv.height = H;
    S.base = makeLayer(S.q, W, H, false);
    S.swap = makeLayer(S.q, W, H, true);
  }

  /* --------------------------------------------------------------- animation */
  function drawStatic() {
    if (!S.base) return;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(S.base, 0, 0);
  }

  function drawGlitch(now) {
    const W = cv.width, H = cv.height, cwd = W / COLS, chd = H / ROWS;
    const k = Math.floor((now - S.glitchSeed) / 45); let seed = (S.glitchSeed + k * 131) >>> 0;
    const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
    for (let i = 0; i < 4; i++) {
      const sy = Math.round(Math.floor(rnd() * ROWS) * chd), sh = Math.round(chd * (1 + Math.floor(rnd() * 3)));
      const dx = Math.round((rnd() < 0.5 ? -1 : 1) * Math.min(W * 0.08, cwd * (2 + Math.floor(rnd() * 5))));
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(S.base, 0, sy, W, sh, dx, sy, W, sh);
      if (dx > 0) ctx.drawImage(S.base, W - dx, sy, dx, sh, 0, sy, dx, sh);
      else if (dx < 0) ctx.drawImage(S.base, 0, sy, -dx, sh, W + dx, sy, -dx, sh);
    }
  }

  function drawRain(at, cwd, chd) {
    const px = Math.max(5, Math.round(chd * 0.9));
    ctx.font = '400 ' + px + 'px ' + MONO;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const span = ROWS + 16;
    for (const s of RAIN) {
      const head = Math.floor(((at / 1000) * s.speed + s.offset) % span) - s.len;
      for (let k = 0; k < s.len; k++) {
        const r = head - k;
        if (r < 0 || r >= ROWS) continue;
        const fade = k === 0 ? 1 : Math.max(0, 1 - k / s.len) * 0.85;
        ctx.globalAlpha = fade;
        ctx.fillStyle = k === 0 ? '#ffffff' : (k < 3 ? '#dcd8cf' : '#9a958c');
        const ch = ((s.seed + r * 7 + Math.floor(at / 140 + k)) % 2) ? '0' : '1';
        ctx.fillText(ch, (s.col + 0.5) * cwd, (r + 0.5) * chd + chd * 0.04);
      }
    }
    ctx.globalAlpha = 1;
  }

  function drawFrame(now) {
    if (!S.base) return;
    const W = cv.width, H = cv.height, cwd = W / COLS, chd = H / ROWS;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    const at = now - S.revealStart, elapsed = at / 1000;
    if (elapsed < 1.5) {
      // diagonal column cascade
      ctx.fillStyle = '#0b0b0a'; ctx.fillRect(0, 0, W, H);
      ctx.font = '400 ' + Math.max(5, Math.round(chd * 0.9)) + 'px ' + MONO;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      for (let c = 0; c < COLS; c++) {
        const cs = 0.08 + (c / COLS) * 0.85, p = clamp((elapsed - cs) / 0.55, 0, 1);
        if (p <= 0) continue;
        const sx = Math.round(c * cwd), sw = Math.max(1, Math.round((c + 1) * cwd) - sx);
        const hpx = Math.max(1, Math.round(ROWS * chd * p));
        ctx.drawImage(S.base, sx, 0, sw, hpx, sx, 0, sw, hpx);
        if (p < 1) {
          const fr = Math.min(ROWS - 1, Math.floor(p * ROWS));
          ctx.fillStyle = '#ffffff';
          ctx.fillText(((c * 7 + fr * 13 + Math.floor(at / 80)) % 2) ? '0' : '1', (c + 0.5) * cwd, (fr + 0.5) * chd + chd * 0.04);
        }
      }
    } else {
      drawStatic();
      // diagonal shimmer: the swapped layer clipped behind a rotated slit
      const bw = Math.max(70, W * 0.15);
      let bx;
      if (S.pointerX !== null && DBG_T === null) bx = S.pointerX;
      else { const range = W + bw * 2; bx = ((at * 0.115) % range) - bw; }
      const cx = W / 2, cy = H / 2;
      ctx.save();
      ctx.translate(cx, cy); ctx.rotate(20 * Math.PI / 180);
      ctx.beginPath(); ctx.rect(bx - cx - bw / 2, -H, bw, 2 * H); ctx.clip();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(S.swap, 0, 0);
      ctx.restore();
      // falling binary rain over the face
      drawRain(at, cwd, chd);
    }
    if (S.glitchUntil > now) drawGlitch(now);
  }

  let rafId = 0, wasGlitching = false;
  function kick() { if (!rafId) rafId = requestAnimationFrame(tick); }
  function tick(now) {
    rafId = 0;
    if (!S.base) return;
    if (S.glitchUntil > now) { drawFrame(now); wasGlitching = true; kick(); return; }
    if (wasGlitching) { wasGlitching = false; if (!S.motion) { drawStatic(); return; } }
    if (!S.motion) return;
    // occasional glitch slices during the hold
    if (S.revealStart && now - S.revealStart > 1700 && now >= S.nextGlitch) {
      S.glitchSeed = (Math.random() * 1e9) | 0;
      S.glitchUntil = now + 220;
      S.nextGlitch = now + 3600 + Math.random() * 2800;
    }
    drawFrame(now);
    kick();
  }

  function triggerGlitch() {
    S.glitchSeed = (Math.random() * 1e9) | 0;
    S.glitchUntil = performance.now() + 240;
    kick();
  }

  /* ---------------------------------------------------------------- events */
  cv.addEventListener('pointermove', e => { const r = cv.getBoundingClientRect(); S.pointerX = (e.clientX - r.left) / r.width * cv.width; });
  cv.addEventListener('pointerleave', () => { S.pointerX = null; });
  cv.addEventListener('click', triggerGlitch);
  let rzT = 0;
  window.addEventListener('resize', () => {
    clearTimeout(rzT);
    rzT = setTimeout(() => {
      if (!S.q) return;
      layout();
      S.revealStart = performance.now() - 2000;
      if (S.motion) kick(); else drawStatic();
    }, 140);
  });

  function render() {
    if (!S.prep) return;
    S.q = floydSteinberg(downsample(S.prep));
    layout();
    const now = performance.now();
    S.revealStart = now;
    S.nextGlitch = now + 3600;
    if (DBG_T !== null) {
      // debug: paint a single deterministic frame at DBG_T seconds and stop
      S.motion = false;
      S.revealStart = now - DBG_T * 1000;
      drawFrame(now);
      return;
    }
    if (S.motion) kick(); else drawStatic();
  }

  /* ---------------------------------------------------------------- avatar */
  function placeholder(msg) {
    const { W, H } = layerSize();
    cv.width = W; cv.height = H;
    ctx.fillStyle = '#0b0b0a'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#9a958c'; ctx.font = '500 ' + Math.round(14 * Math.max(1, W / 900)) + 'px ' + MONO;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(msg, W / 2, H / 2);
  }

  function loadAvatar() {
    let fellBack = false;
    const img = new Image();
    img.onload = () => { try { S.prep = prepare(img); render(); } catch (e) { fallback(); } };
    img.onerror = fallback;
    function fallback() {
      if (fellBack) { placeholder('AVATAR UNAVAILABLE'); return; }
      fellBack = true;
      const local = new Image();
      local.onload = () => { try { S.prep = prepare(local); render(); } catch (e) { placeholder('RENDER FAILED'); } };
      local.onerror = () => placeholder('AVATAR UNAVAILABLE');
      local.src = 'avatar.png';
    }
    // Live avatar from GitHub's CDN (CORS enabled); not part of the API rate limit.
    img.crossOrigin = 'anonymous';
    img.src = 'https://github.com/sudobrrr.png?size=460';
  }

  /* ------------------------------------------------------------------ data */
  function renderData(d) {
    const st = d.stats || {};
    const stats = [
      [fmt(st.contributions), 'CONTRIBUTIONS'],
      [fmt(st.commits), 'COMMITS'],
      [fmt(st.prs), 'PULL REQUESTS'],
      [fmt(st.repos), 'PUBLIC REPOS']
    ];
    $('#stats').innerHTML = stats.map(x => '<div class="stat"><b>' + esc(x[0]) + '</b><span>' + esc(x[1]) + '</span></div>').join('');
    $('#subline').textContent = (st.prs || 0) + ' PRs raised · ' + (st.merged || 0) + ' merged · ' + (st.upstream_merged || 0) + ' merged upstream in raspberrypi/linux · ' + (st.open || 0) + ' open · ' + (st.issues || 0) + ' issues · ' + (st.contributions_this_year || 0) + ' this year';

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
    $('#orgs').innerHTML = orgs.length
      ? orgs.map(o => '<a class="org" href="https://github.com/' + encodeURIComponent(o) + '" target="_blank" rel="noopener">@' + esc(o) + '</a>').join('')
      : '<span class="missing">No organisation pull requests found.</span>';

    const stack = d.stack || [];
    $('#stack').innerHTML = stack.map(row => {
      const links = (row.repos || []).map(r => {
        const full = r.includes('/') ? r : ((d.login || 'sudobrrr') + '/' + r);
        return '<a href="https://github.com/' + esc(full) + '" target="_blank" rel="noopener">' + esc(r) + '</a>';
      }).join('<span class="sep">·</span>');
      return '<div class="srow"><span class="layer">' + esc(row.layer || '') + '</span><span class="repos">' + links + '</span></div>';
    }).join('');
  }

  function loadData() {
    fetch('data.json?t=' + Date.now(), { cache: 'no-store' })
      .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(renderData)
      .catch(() => { $('#stats').innerHTML = '<p class="missing">Could not load data.json.</p>'; });
  }

  placeholder('RENDERING…');
  loadAvatar();
  loadData();
})();

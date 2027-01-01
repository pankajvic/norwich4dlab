/* Norwich 4D Lab: site interactions. No dependencies. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const DPR = () => Math.min(1.75, devicePixelRatio || 1);

  /* Menu and dropdowns */
  const toggle = $('.menu-toggle'), nav = $('.nav');
  const setMenu = open => { nav.classList.toggle('open', open); toggle.setAttribute('aria-expanded', open); };
  toggle && toggle.addEventListener('click', () => setMenu(!nav.classList.contains('open')));
  toggle && document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && nav.classList.contains('open')) { setMenu(false); toggle.focus(); }
  });
  $$('.drop > button').forEach(b => b.addEventListener('click', () => {
    const d = b.parentElement, open = d.classList.toggle('open'); b.setAttribute('aria-expanded', open);
  }));

  /* Scroll progress */
  const bar = $('.progress');
  const onScroll = () => { const h = document.documentElement;
    bar && (bar.style.width = (h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight) * 100) + '%'); };
  addEventListener('scroll', onScroll, { passive: true }); onScroll();

  /* Reveal on scroll */
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { threshold: .1 });
  $$('.reveal').forEach(el => io.observe(el));

  /* Count-up numbers */
  const cio = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return; const el = e.target, end = +el.dataset.count, t0 = performance.now(), dur = reduce ? 0 : 1800;
    const step = t => { const k = dur ? Math.min(1, (t - t0) / dur) : 1; el.textContent = Math.round(end * (1 - Math.pow(1 - k, 4))).toLocaleString('en-GB') + (el.dataset.suffix || '');
      if (k < 1) requestAnimationFrame(step); }; requestAnimationFrame(step); cio.unobserve(el);
  }), { threshold: .4 });
  $$('[data-count]').forEach(el => cio.observe(el));

  /* Pause and play for moving content (WCAG 2.2.2): the hero heart, the rotating words and the other canvases */
  let paused = false; const resumers = [];
  const mt = $('.motion-toggle');
  mt && mt.addEventListener('click', () => {
    paused = !paused; mt.setAttribute('aria-pressed', paused); mt.setAttribute('aria-label', paused ? 'Play animation' : 'Pause animation');
    if (!paused) resumers.forEach(f => f());
  });

  /* Word rotator */
  const rot = $('.rotator');
  if (rot) { const w = rot.dataset.words.split('|'); let i = 0; const set = () => rot.innerHTML = '<span>' + w[i] + '</span>'; set();
    if (!reduce) setInterval(() => { if (paused) return; i = (i + 1) % w.length; set(); }, 2800); }

  /* Run an animation only while its canvas is on screen, the tab is visible and motion is not paused */
  const animate = (canvas, frame) => {
    let on = false, raf = 0;
    const loop = t => { frame(t); if (on && !reduce && !paused) raf = requestAnimationFrame(loop); };
    const start = () => { cancelAnimationFrame(raf); if (on && !paused) raf = requestAnimationFrame(loop); };
    new IntersectionObserver(([e]) => { on = e.isIntersecting && !document.hidden; start(); }).observe(canvas);
    document.addEventListener('visibilitychange', () => { on = !document.hidden; start(); });
    resumers.push(start);
    frame(performance.now());
  };
  const fit = (c, ctx) => { const d = DPR(); const W = c.clientWidth, H = c.clientHeight; c.width = W * d; c.height = H * d; ctx.setTransform(d, 0, 0, d, 0, 0); return [W, H]; };

  /* Heartbeat envelope: a lub-dub at about 64 beats a minute. Returns contraction 0..1 */
  const beatAt = t => { const ph = (t / 940) % 1;
    return Math.exp(-Math.pow((ph - .06) / .045, 2)) + .55 * Math.exp(-Math.pow((ph - .24) / .05, 2)); };

  /* ---------------- The beating heart (home hero) ----------------
     The heart is drawn the way MRI sees it: a stack of short-axis slices through the
     classic implicit heart surface, contracting with each beat, with blood-flow
     particles inside coloured like a 4D flow velocity map (blue slow, red fast). */
  const hc = $('#heart');
  if (hc) {
    const ctx = hc.getContext('2d'); let W, H;
    const F = (x, y, z) => { const a = x * x + 2.25 * y * y + z * z - 1; return a * a * a - x * x * z * z * z - .1125 * y * y * z * z * z; };
    const march = (ox, oy, oz, dx, dy, dz, hi = 1.6) => { let lo = 0; // distance to the surface along a ray from an inside point
      for (let k = 0; k < 20; k++) { const m = (lo + hi) / 2; F(ox + dx * m, oy + dy * m, oz + dz * m) < 0 ? lo = m : hi = m; } return lo; };
    // short-axis slices: closed rings at evenly spaced heights
    const slices = [];
    for (let z = -.96; z <= 1.22; z += .08) {
      const ring = []; let ok = true;
      for (let i = 0; i <= 72; i++) { const th = i / 72 * 6.2832, dx = Math.cos(th), dy = Math.sin(th);
        let ox = 0; if (F(0, 0, z) >= 0) ox = Math.sign(dx || 1) * .62; // above the cleft, march from each lobe
        if (F(ox, 0, z) >= 0) { ok = false; break; }
        const r = march(ox, 0, z, dx, dy, 0, 1.3); ring.push([ox + dx * r, dy * r, z]); }
      if (ok) slices.push(ring);
    }
    // long-axis meridians for a wire-frame feel
    const meridians = [];
    for (let j = 0; j < 12; j++) { const ph = j / 12 * 6.2832, line = [];
      for (let i = 0; i <= 40; i++) { const el = -1.45 + i / 40 * 2.9, dx = Math.cos(el) * Math.cos(ph), dy = Math.cos(el) * Math.sin(ph), dz = Math.sin(el);
        const r = march(0, 0, 0, dx, dy, dz); line.push([dx * r, dy * r, dz * r]); }
      meridians.push(line); }
    const sparks = Array.from({ length: 1400 }, () => { const u = Math.random() * 2 - 1, t = Math.random() * 6.283, q = Math.sqrt(1 - u * u);
      const d = [q * Math.cos(t), q * Math.sin(t), u], r = march(0, 0, 0, ...d); return [d[0] * r, d[1] * r, d[2] * r]; });
    const inside = () => { for (;;) { const p = [Math.random() * 2 - 1, Math.random() * 1.4 - .7, Math.random() * 2 - .9];
      if (F(p[0] * 1.25, p[1] * 1.25, p[2] * 1.25) < 0) return p; } };
    const flow = Array.from({ length: 420 }, () => ({ p: inside(), h: [], life: Math.random() * 160 }));
    const vcol = v => { const s = [[40, 110, 255], [0, 215, 255], [255, 225, 60], [255, 60, 70]]; const x = Math.min(.999, Math.max(0, v)) * 3, i = x | 0, f = x - i;
      const a = s[i], b = s[i + 1]; return `rgb(${a[0] + (b[0] - a[0]) * f | 0},${a[1] + (b[1] - a[1]) * f | 0},${a[2] + (b[2] - a[2]) * f | 0})`; };
    let mx = 0, my = 0;
    addEventListener('pointermove', e => { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; }, { passive: true });
    const size = () => [W, H] = fit(hc, ctx); size(); addEventListener('resize', size);
    let last = 0;
    animate(hc, t => {
      const dt = Math.min(50, t - (last || t)); last = t;
      ctx.clearRect(0, 0, W, H);
      const wide = W > 900, cx = W * (wide ? .71 : .5), cy = H * (wide ? .47 : .6), R = Math.min(W * (wide ? .2 : .36), H * .27);
      const b = reduce ? .3 : beatAt(t), sx = 1 - .085 * b, sz = 1 - .045 * b;
      const yaw = .62 * Math.sin(t / 4200) + mx * .5, pitch = -.22 + .12 * Math.sin(t / 5300) + my * .25, cyw = Math.cos(yaw), syw = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), tilt = .32;
      const proj = (x, y, z) => { x *= sx; y *= sx; z *= sz;
        const x1 = x * cyw - y * syw, y1 = x * syw + y * cyw;
        const y2 = y1 * cp - z * sp, z2 = y1 * sp + z * cp;
        const xr = x1 * Math.cos(tilt) - z2 * Math.sin(tilt), zr = x1 * Math.sin(tilt) + z2 * Math.cos(tilt); // anatomical tilt
        const s = 3.4 / (3.4 + y2); return [cx + xr * R * s, cy - zr * R * s, y2]; };
      const g = ctx.createRadialGradient(cx, cy, R * .2, cx, cy, R * 2.2);
      g.addColorStop(0, `rgba(224,40,62,${.16 + .2 * b})`); g.addColorStop(.6, 'rgba(158,20,40,.06)'); g.addColorStop(1, 'rgba(224,40,62,0)');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      ctx.globalCompositeOperation = 'lighter'; ctx.lineJoin = 'round';
      const stroke = (pts, width, col) => { let prev = null;
        for (const q of pts) { const P = proj(...q);
          if (prev) { const f = 1 - (prev[2] + P[2] + 2) / 4; // 1 = nearest the viewer
            ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(P[0], P[1]);
            ctx.strokeStyle = col(f); ctx.lineWidth = width * (.5 + f); ctx.stroke(); }
          prev = P; } };
      for (const m of meridians) stroke(m, .7, f => `rgba(255,120,140,${.03 + .14 * f * f})`);
      slices.forEach((ring, i) => { const pulse = .5 + .5 * Math.sin(i * .5 - t / 300);
        stroke(ring, 1, f => `rgba(${235 + 20 * f | 0},${50 + 90 * f * pulse | 0},${70 + 30 * f | 0},${.09 + (.55 + .3 * b) * f * f})`); });
      for (const q of sparks) { const [X, Y, D] = proj(...q), f = 1 - (D + 1) / 2; if (f < .45) continue;
        ctx.fillStyle = `rgba(255,${150 + 90 * f | 0},${160 + 60 * f | 0},${.25 * f + .2 * b * f})`; ctx.fillRect(X, Y, 1.3, 1.3); }
      // blood flow: a swirl round the long axis, pushed towards the outflow in systole
      const k = dt / 16;
      for (const fl of flow) {
        const [x, y, z] = fl.p, rr = Math.hypot(x, y) + .08, swirl = .006 + .006 * (1 - b);
        const v = [(-y / rr) * swirl - x * .003 * b, (x / rr) * swirl - y * .003 * b, .02 * b * (1.1 - Math.min(1, rr)) - .0045 * (1 - b)];
        fl.p = [x + v[0] * k, y + v[1] * k, z + v[2] * k]; fl.h.push(fl.p); if (fl.h.length > 7) fl.h.shift();
        const speed = Math.hypot(...v) / .022;
        if (--fl.life < 0 || F(fl.p[0] * 1.2, fl.p[1] * 1.2, fl.p[2] * 1.2) > 0) { fl.p = inside(); fl.h = []; fl.life = 80 + Math.random() * 140; continue; }
        if (fl.h.length < 2) continue;
        ctx.beginPath(); fl.h.forEach((q, i) => { const [X, Y] = proj(...q); i ? ctx.lineTo(X, Y) : ctx.moveTo(X, Y); });
        ctx.strokeStyle = vcol(speed); ctx.globalAlpha = .28 + .35 * b; ctx.lineWidth = 1.1; ctx.stroke(); ctx.globalAlpha = 1;
      }
      ctx.globalCompositeOperation = 'source-over';
    });
  }

  /* Inner-page heroes: drifting red spins and slow rings, pulsing with the same heartbeat */
  $$('.page-hero canvas').forEach(c => {
    const ctx = c.getContext('2d'); let W, H, pts = [];
    const size = () => { [W, H] = fit(c, ctx); pts = Array.from({ length: Math.round(W * H / 7000) }, () => ({ x: Math.random() * W, y: Math.random() * H, a: Math.random() * 6.28, s: .2 + Math.random() * .8 })); };
    size(); addEventListener('resize', size);
    animate(c, t => {
      ctx.clearRect(0, 0, W, H); const b = reduce ? 0 : beatAt(t), ox = W * .85, oy = H * .2;
      for (let k = 0; k < 12; k++) { const r = (k * 70 + t * .03) % 840 + b * 6;
        ctx.beginPath(); ctx.arc(ox, oy, r, 0, 6.28); ctx.strokeStyle = `rgba(224,40,62,${Math.max(0, .22 - r / 4000)})`; ctx.stroke(); }
      for (const p of pts) { p.a += .01 * p.s; p.x += Math.cos(p.a) * .2 * p.s; p.y -= .12 * p.s; if (p.y < -4) p.y = H + 4;
        const near = Math.hypot(p.x - ox, p.y - oy) < 320; ctx.beginPath(); ctx.arc(p.x, p.y, near ? 1.2 + b : 1.1, 0, 6.28);
        ctx.fillStyle = near ? `rgba(255,120,135,${.3 + b * .5})` : 'rgba(255,220,222,.22)'; ctx.fill(); }
    });
  });

  /* ECG strip */
  $$('canvas.ecg-strip').forEach(c => {
    const ctx = c.getContext('2d'); let W, H, off = 0, last = 0;
    const size = () => [W, H] = fit(c, ctx); size(); addEventListener('resize', size);
    const L = 240, ecg = u => { const g = (m, w, a) => a * Math.exp(-Math.pow((u - m) / w, 2));
      return g(.18, .025, .12) - g(.30, .008, .12) + g(.32, .010, 1) - g(.345, .010, .25) + g(.55, .05, .25); };
    animate(c, t => { off += Math.min(64, t - (last || t)) * .255; last = t; ctx.clearRect(0, 0, W, H);
      const base = H * .66, amp = H * .55, gr = ctx.createLinearGradient(0, 0, W, 0);
      gr.addColorStop(0, 'rgba(224,40,62,.05)'); gr.addColorStop(.75, 'rgba(255,77,98,.75)'); gr.addColorStop(1, '#ff8a97');
      ctx.beginPath(); for (let x = 0; x <= W; x += 1.5) { const u = ((x + off) % L + L) % L / L, y = base - ecg(u) * amp; x ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }
      ctx.strokeStyle = gr; ctx.lineWidth = 2; ctx.shadowColor = 'rgba(255,60,80,.9)'; ctx.shadowBlur = 8; ctx.stroke(); ctx.shadowBlur = 0; });
  });

  /* Looping MRI clips: load when near the screen, play only while visible, pause when off screen */
  const lio = new IntersectionObserver(es => es.forEach(e => { const v = e.target;
    if (e.isIntersecting) { if (v.preload === 'none') { v.preload = 'auto'; v.load(); } lio.unobserve(v); } }), { rootMargin: '300px' });
  const vio = new IntersectionObserver(es => es.forEach(e => { const v = e.target;
    if (e.isIntersecting) { if (!reduce) v.play().catch(() => {}); } else v.pause(); }), { threshold: .2 });
  $$('video.clip').forEach(v => { lio.observe(v); vio.observe(v); });

  /* YouTube: show a thumbnail until clicked, then load the privacy-enhanced player */
  $$('lite-youtube').forEach(el => el.querySelector('a').addEventListener('click', e => { e.preventDefault();
    el.innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${el.getAttribute('videoid')}?autoplay=1&rel=0" title="${el.getAttribute('title')}" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>`; }));

  /* Publications: search, filter, sort */
  const list = $('#papers');
  if (list) {
    const items = $$('.paper', list), q = $('#q'), th = $('#theme'), yr = $('#year'), so = $('#sort'), cnt = $('#count');
    const text = new Map(items.map(li => [li, li.textContent.toLowerCase()]));
    const params = new URLSearchParams(location.search); if (params.get('theme')) th.value = params.get('theme');
    const run = () => {
      const s = q.value.trim().toLowerCase(), t = th.value, y = yr.value; let n = 0;
      items.forEach(li => { const ok = (!s || text.get(li).includes(s)) && (!t || li.dataset.theme.split('|').includes(t)) && (!y || li.dataset.year === y);
        li.hidden = !ok; n += ok; });
      const key = so.value === 'cites' ? li => -+li.dataset.cites : li => -Date.parse(li.dataset.date || 0);
      items.slice().sort((a, b) => key(a) - key(b)).forEach(li => list.appendChild(li));
      cnt.textContent = `${n} of ${items.length} papers`;
    };
    [q, th, yr, so].forEach(el => el.addEventListener('input', run)); run();
  }

  /* Press wall: filter clippings by study */
  const pf = $('#press-filter');
  if (pf) pf.addEventListener('click', e => { const b = e.target.closest('.chip'); if (!b) return;
    $$('.chip', pf).forEach(c => c.classList.toggle('on', c === b));
    $$('#presswall .clipping').forEach(c => { c.hidden = !!b.dataset.f && c.dataset.story !== b.dataset.f; }); });

  $$('[data-thisyear]').forEach(e => e.textContent = new Date().getFullYear());
})();

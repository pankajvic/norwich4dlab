/* Altmetric attention, read live from the official Altmetric badges on the page.
   Each badge fetches its paper's record for display; we add those records up, so the
   totals are exactly what the badges show and always current. Papers with no online
   attention have no record and count as zero. */
(() => {
  const fmt = n => Math.round(n).toLocaleString('en-GB');
  const SOURCES = [
    ['News outlets', 'cited_by_msm_count'], ['Policy documents', 'cited_by_policies_count'],
    ['X posts', 'cited_by_tweeters_count'], ['Bluesky', 'cited_by_bluesky_count'], ['Blogs', 'cited_by_feeds_count'],
    ['Wikipedia', 'cited_by_wikipedia_count'], ['Patents', 'cited_by_patents_count'], ['Guidelines', 'cited_by_guidelines_count'],
    ['Videos', 'cited_by_videos_count'], ['Peer review', 'cited_by_peer_review_sites_count']];

  // Collect badge records as they arrive; resolve when the set stops growing.
  const collect = onUpdate => new Promise(resolve => {
    let last = -1, still = 0, t0 = Date.now();
    const tick = () => {
      const recs = {};
      const groups = (window._altmetric && _altmetric.badges) || {};
      Object.values(groups).forEach(g => Object.values(g || {}).forEach(b => {
        const info = b && b.altmetric_info, el = b && b.element;
        if (info && el) recs[el.dataset.pmid || info.pmid || info.doi] = { info, el };
      }));
      const n = Object.keys(recs).length;
      if (n !== last) { last = n; still = 0; onUpdate && onUpdate(recs); } else still++;
      if ((still > 6 && n > 0) || Date.now() - t0 > 40000) return resolve(recs);
      setTimeout(tick, 700);
    };
    tick();
  });

  /* ---- Publications page: score beside each donut, live total, sort by attention ---- */
  const list = document.getElementById('papers');
  if (list) {
    const sort = document.getElementById('sort');
    if (sort && !sort.querySelector('[value=alt]')) sort.insertAdjacentHTML('beforeend', '<option value="alt">Most online attention (Altmetric)</option>');
    collect(recs => {
      let total = 0;
      Object.entries(recs).forEach(([pm, { info, el }]) => {
        total += info.score || 0;
        const li = el.closest('.paper'); if (!li) return;
        li.dataset.alt = Math.round(info.score || 0);
        const meta = li.querySelector('.paper-meta');
        if (meta && !meta.querySelector('.alt-score')) meta.insertAdjacentHTML('beforeend', `<span class="alt-score" title="Altmetric attention score">Altmetric ${fmt(info.score)}</span>`);
      });
      const t = document.getElementById('alt-total');
      if (t) { t.textContent = fmt(total); t.closest('div').hidden = false; }
    });
    sort && sort.addEventListener('input', () => {
      if (sort.value !== 'alt') return;
      [...list.children].sort((a, b) => (+b.dataset.alt || 0) - (+a.dataset.alt || 0)).forEach(li => list.appendChild(li));
    });
  }

  /* ---- Impact page: totals, by-year growth, sources, and a 3D attention landscape ---- */
  const box = document.getElementById('altmetric');
  if (!box) return;
  (async () => {
    const d = await (await fetch('/static/data/impact.json')).json();
    // one hidden badge per paper makes the official script fetch every record
    const loader = document.createElement('div'); loader.className = 'alt-loader'; loader.setAttribute('aria-hidden', 'true');
    loader.innerHTML = d.points.map(p => `<div class="altmetric-embed" data-badge-type="1" data-hide-no-mentions="true" data-pmid="${p.pm}"></div>`).join('');
    document.body.appendChild(loader);
    const s = document.createElement('script'); s.src = 'https://d1bxh8uas1mnw7.cloudfront.net/assets/embed.js'; s.async = true; document.head.appendChild(s);
    const status = document.getElementById('alt-status');
    const recs = await collect(r => { status.textContent = `Reading Altmetric records… ${Object.keys(r).length} papers so far`; });
    const byPm = Object.fromEntries(d.points.map(p => [p.pm, p]));
    const rows = Object.entries(recs).map(([pm, { info }]) => ({ pm, info, p: byPm[pm] })).filter(r => r.p);
    if (!rows.length) { status.textContent = 'Altmetric records could not be loaded just now. The badges on the publications page show each paper.'; return; }
    const total = rows.reduce((a, r) => a + (r.info.score || 0), 0);
    const sum = k => rows.reduce((a, r) => a + (+r.info[k] || 0), 0);
    const readers = rows.reduce((a, r) => a + (+(r.info.readers || {}).mendeley || 0), 0);
    status.textContent = `${rows.length} of ${d.points.length} papers have recorded online attention.`;
    document.getElementById('alt-tiles').innerHTML = [
      [fmt(total), 'total Altmetric attention score'], [fmt(sum('cited_by_msm_count')), 'news stories'],
      [fmt(sum('cited_by_policies_count')), 'policy documents'], [fmt(sum('cited_by_tweeters_count') + sum('cited_by_bluesky_count')), 'people posting on X and Bluesky'],
      [fmt(readers), 'Mendeley readers'], [fmt(rows.length), 'papers with online attention']
    ].map(([b, t]) => `<div><b>${b}</b><span>${t}</span></div>`).join('');

    const ink = '#f6ecec', muted = '#a88e90', grid = 'rgba(255,190,195,.12)';
    const base = { paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', font: { family: 'Inter, system-ui', color: ink, size: 12 },
      hoverlabel: { bgcolor: '#1b0d10', bordercolor: '#ff8a97', font: { color: ink } } };
    const cfg = { displaylogo: false, responsive: true };
    // cumulative attention by the year each paper was published
    const years = d.years, perYear = years.map(y => rows.filter(r => r.p.y === y).reduce((a, r) => a + (r.info.score || 0), 0));
    let run = 0; const cum = perYear.map(v => (run += v));
    Plotly.newPlot('alt-cum', [{ x: years, y: cum, type: 'scatter', mode: 'lines', fill: 'tozeroy', line: { color: '#e8b04b', width: 2, shape: 'spline', smoothing: .4 },
      fillcolor: '#e8b04b33', hovertemplate: 'Papers published up to %{x}: <b>%{y:,.0f}</b> attention<extra></extra>' }],
      { ...base, margin: { l: 56, r: 12, t: 8, b: 36 }, hovermode: 'x', showlegend: false,
        xaxis: { color: muted, gridcolor: 'rgba(0,0,0,0)' }, yaxis: { color: muted, gridcolor: grid, rangemode: 'tozero' } }, { ...cfg, displayModeBar: false });
    // where the attention comes from
    const src = SOURCES.map(([n, k]) => [n, sum(k)]).filter(([, v]) => v > 0).sort((a, b) => a[1] - b[1]);
    const srcMax = src.length ? src[src.length - 1][1] : 1;
    document.getElementById('alt-sources').innerHTML = '<div class="hbars">' + src.slice().reverse().map(([n, v]) =>
      `<div class="hbar"><span>${n}</span><div><i style="width:${Math.max(1.5, 100 * v / srcMax)}%"></i></div><b>${fmt(v)}</b></div>`).join('') + '</div>';
    // 3D: cumulative mentions by source and publication year
    const top = SOURCES.filter(([, k]) => sum(k) > 0).slice(0, 6);
    const raw = top.map(([, k]) => { let r = 0; return years.map(y => (r += rows.filter(x => x.p.y === y).reduce((a, x) => a + (+x.info[k] || 0), 0))); });
    const z = raw.map(r => r.map(v => Math.log10(1 + v))); // log scale, so news and policy are not flattened by social media
    Plotly.newPlot('alt-3d', [{ type: 'surface', x: years, y: top.map((_, i) => i), z, showscale: false,
      colorscale: [[0, '#1d0b04'], [.3, '#6b3a08'], [.65, '#c98500'], [1, '#ffe6a6']], customdata: raw.map((r, i) => r.map(v => [top[i][0], v])),
      hovertemplate: '<b>%{customdata[0]}</b><br>papers to %{x}: %{customdata[1]:,} mentions<extra></extra>' }],
      { ...base, margin: { l: 0, r: 0, t: 0, b: 0 }, scene: {
        xaxis: { title: { text: 'Year published' }, color: muted, gridcolor: grid, showbackground: false },
        yaxis: { title: { text: '' }, tickvals: top.map((_, i) => i), ticktext: top.map(t => t[0]), color: muted, gridcolor: grid, showbackground: false },
        zaxis: { title: { text: 'Mentions (cumulative, log)' }, tickvals: [0, 1, 2, 3, 4], ticktext: ['0', '10', '100', '1,000', '10,000'], color: muted, gridcolor: grid, showbackground: false },
        camera: { eye: { x: -1.25, y: -1.15, z: .6 } }, aspectratio: { x: 1.5, y: 1.1, z: .75 } } }, cfg);
    // top papers by attention, with their donuts
    const best = rows.sort((a, b) => b.info.score - a.info.score).slice(0, 10);
    document.querySelector('#alt-top tbody').innerHTML = best.map(r => `<tr><td><a href="${r.p.u}" target="_blank" rel="noopener">${r.p.t}</a><br><small style="color:var(--muted)">${r.p.j} ${r.p.y} · ${fmt(r.info.cited_by_msm_count || 0)} news · ${fmt(r.info.cited_by_policies_count || 0)} policy</small></td><td class="num">${fmt(r.info.score)}</td></tr>`).join('');
  })();
})();

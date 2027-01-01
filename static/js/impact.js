/* Research impact: simple 2D charts (Plotly basic). Data: /static/data/impact.json, rebuilt daily. */
// Plotly loads only when the charts come near the screen; altmetric.js waits on the same promise.
window.plotlyReady = new Promise(resolve => {
  const el = document.getElementById('cites-cum') || document.querySelector('.plot2d');
  const load = () => { const s = document.createElement('script'); s.src = 'https://cdn.plot.ly/plotly-basic-2.35.2.min.js'; s.onload = resolve; document.head.appendChild(s); };
  if (!el || !('IntersectionObserver' in window)) return load();
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); load(); } }, { rootMargin: '600px' });
  io.observe(el);
});
(async () => {
  const d = await (await fetch('/static/data/impact.json')).json();
  await window.plotlyReady;
  const ink = '#f6ecec', muted = '#a88e90', grid = 'rgba(255,190,195,.12)';
  const fmt = n => Math.round(n).toLocaleString('en-GB');
  const cfg = { displaylogo: false, responsive: true, displayModeBar: false };
  const layout = extra => ({ paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', showlegend: false,
    font: { family: 'Inter, system-ui, sans-serif', color: ink, size: 12 }, margin: { l: 56, r: 24, t: 24, b: 36 },
    hoverlabel: { bgcolor: '#1b0d10', bordercolor: '#ff8a97', font: { color: ink } }, hovermode: 'x',
    xaxis: { color: muted, gridcolor: 'rgba(0,0,0,0)', fixedrange: true },
    yaxis: { color: muted, gridcolor: grid, rangemode: 'tozero', separatethousands: true, fixedrange: true }, ...extra });
  const area = (id, x, y, label, colour) => Plotly.newPlot(id, [{
    x, y, type: 'scatter', mode: 'lines+markers', line: { color: colour, width: 2.5, shape: 'spline', smoothing: .3 }, marker: { size: 6, color: colour },
    fill: 'tozeroy', fillcolor: colour + '2a', hovertemplate: '%{x}: <b>%{y:,}</b> ' + label + '<extra></extra>' }],
    layout({ annotations: [{ x: x[x.length - 1], y: y[y.length - 1], text: `<b>${fmt(y[y.length - 1])}</b>`, showarrow: false, yshift: 16, xanchor: 'right', font: { color: '#fff', size: 14 } }] }), cfg);
  const bars = (id, x, y, label, colour) => Plotly.newPlot(id, [{
    x, y, type: 'bar', marker: { color: x.map((_, i) => i === x.length - 1 ? colour + '80' : colour) },
    hovertemplate: '%{x}: <b>%{y:,}</b> ' + label + '<extra></extra>' }], layout({ bargap: .25 }), cfg);

  // 1. citations (Google Scholar) — the headline, then the yearly detail
  area('cites-cum', d.cite_years, d.cites_cum, 'citations to date', '#e8b04b');
  bars('cites-year', d.cite_years, d.cites_year, 'citations', '#e8b04b');
  // 2. papers
  area('papers-cum', d.years, d.papers_cum, 'papers to date', '#ff4d62');
  bars('papers-year', d.years, d.papers_year, 'papers', '#ff4d62');
  // 4. themes as labelled horizontal bars, sorted
  const hbars = (id, values) => {
    const rows = d.themes.map((t, i) => [t, values[i], d.colours[i]]).sort((a, b) => b[1] - a[1]);
    const max = rows[0][1] || 1;
    document.getElementById(id).innerHTML = '<div class="hbars">' + rows.map(([t, v, c]) =>
      `<a class="hbar" href="/publications?theme=${encodeURIComponent(t)}"><span>${t}</span><div><i style="width:${Math.max(1.5, 100 * v / max)}%;background:${c}"></i></div><b>${fmt(v)}</b></a>`).join('') + '</div>';
  };
  hbars('theme-papers', d.theme_papers);
  hbars('theme-cites', d.theme_cites);
  // most-cited table
  const tb = document.querySelector('#top-table tbody');
  d.points.slice().sort((a, b) => b.c - a.c).slice(0, 8).forEach(p => {
    const tr = document.createElement('tr'); tr.innerHTML = `<td><a href="${p.u}" target="_blank" rel="noopener">${p.t}</a></td><td>${p.y}</td><td class="num">${fmt(p.c)}</td>`; tb.appendChild(tr); });
  // daily record
  if (d.history.length > 1) area('tracker', d.history.map(h => h.d), d.history.map(h => h.c), 'citations', '#ff8a97');
  else document.getElementById('tracker').innerHTML = `<p class="note" style="padding:30px 10px">Daily recording started on ${d.history[0] ? d.history[0].d : 'the first run'} at ${d.history[0] ? fmt(d.history[0].c) : ''} citations. This chart fills in day by day.</p>`;
})();

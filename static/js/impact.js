/* Research impact charts (Plotly gl3d). Data: /static/data/impact.json, rebuilt daily. */
(async () => {
  const d = await (await fetch('/static/data/impact.json')).json();
  const ink = '#f6ecec', muted = '#a88e90', grid = 'rgba(255,190,195,.12)', font = { family: 'Inter, system-ui, sans-serif', color: ink, size: 12 };
  const cfg = { displaylogo: false, responsive: true, modeBarButtonsToRemove: ['toImage', 'resetCameraLastSave3d', 'hoverClosest3d'] };
  const axis3 = t => ({ title: { text: t, font: { color: muted } }, gridcolor: grid, zerolinecolor: grid, color: muted, backgroundcolor: 'rgba(0,0,0,0)', showbackground: false });
  const base = { paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', font, margin: { l: 0, r: 0, t: 10, b: 0 },
    hoverlabel: { bgcolor: '#1b0d10', bordercolor: '#ff8a97', font: { color: ink, family: font.family } } };
  const fmt = n => n.toLocaleString('en-GB');

  // 1. Impact landscape: cumulative citations by theme and year
  Plotly.newPlot('landscape', [{
    type: 'surface', x: d.years, y: d.themes.map((_, i) => i), z: d.surface,
    colorscale: [[0, '#2a0a10'], [.25, '#6e1020'], [.55, '#c41d36'], [.8, '#ff6a7c'], [1, '#ffe0e4']],
    showscale: false, opacity: .97, contours: { z: { show: true, usecolormap: true, highlightcolor: '#fff', project: { z: true } } },
    customdata: d.surface.map((row, i) => row.map(() => d.themes[i])),
    hovertemplate: '<b>%{customdata}</b><br>%{x}: %{z:,} citations to date<extra></extra>',
    lighting: { ambient: .65, diffuse: .7, specular: .25, roughness: .6 }
  }], { ...base, scene: {
    xaxis: axis3('Year'), zaxis: axis3('Cumulative citations'),
    yaxis: { ...axis3(''), tickvals: d.themes.map((_, i) => i), ticktext: d.themes },
    camera: { eye: { x: -1.2, y: -1.1, z: .55 }, center: { x: 0, y: 0, z: -.12 } }, aspectratio: { x: 1.5, y: 1.2, z: .75 } } }, cfg);

  // 2. Constellation: every paper as a point; one trace per theme so the legend toggles themes
  const yrFrac = p => p.d ? (+p.d.slice(0, 4) + (+p.d.slice(5, 7) - 1) / 12) : p.y;
  const traces = d.themes.concat('Other').map((t, ti) => {
    const ps = d.points.filter(p => p.th === t);
    return { type: 'scatter3d', mode: 'markers', name: t, x: ps.map(yrFrac),
      y: ps.map((p, k) => ti + (((k * 7919) % 100) / 100 - .5) * .6), z: ps.map(p => Math.log10(p.c + 1)),
      text: ps.map(p => p.t), customdata: ps.map(p => [p.j, p.y, p.c, p.u]),
      hovertemplate: '<b>%{text}</b><br>%{customdata[0]} %{customdata[1]} · %{customdata[2]:,} citations<extra>' + t + '</extra>',
      marker: { size: ps.map(p => 3 + Math.min(16, Math.sqrt(p.c) * .55)), color: d.colours[ti] || '#8a7f80', opacity: .9,
        line: { color: '#160b0d', width: 1 } } };
  }).filter(t => t.x.length);
  Plotly.newPlot('constellation', traces, { ...base, showlegend: false, scene: {
    xaxis: axis3('Year published'), yaxis: { ...axis3(''), tickvals: d.themes.map((_, i) => i), ticktext: d.themes },
    zaxis: { ...axis3('Citations'), tickvals: [0, 1, 2, 3], ticktext: ['0', '10', '100', '1,000'] },
    camera: { eye: { x: 1.1, y: -1.15, z: .45 }, center: { x: 0, y: 0, z: -.1 } }, aspectratio: { x: 1.6, y: 1.1, z: .8 } } }, cfg);
  document.getElementById('constellation').on('plotly_click', e => { const u = e.points[0].customdata[3]; if (u) open(u, '_blank', 'noopener'); });
  // legend: always present (more than one series), colour paired with name; click toggles the theme
  const lg = document.getElementById('legend');
  traces.forEach((t, i) => { const b = document.createElement('button'); b.type = 'button';
    b.style.cssText = 'background:none;border:0;color:inherit;cursor:pointer;font:inherit;padding:2px 0';
    b.innerHTML = `<i style="background:${t.marker.color}"></i>${t.name} (${t.x.length})`;
    b.onclick = () => { const v = traces[i].visible === 'legendonly' ? true : 'legendonly'; traces[i].visible = v; b.style.opacity = v === true ? 1 : .4; Plotly.restyle('constellation', { visible: v }, [i]); };
    lg.appendChild(b); });

  // 3. Cumulative 2D charts: one measure per chart, single axis each
  const area = (id, x, y, name, colour) => Plotly.newPlot(id, [{
    x, y, type: 'scatter', mode: 'lines', name, line: { color: colour, width: 2, shape: 'spline', smoothing: .4 },
    fill: 'tozeroy', fillcolor: colour + '33', hovertemplate: '%{x}: <b>%{y:,}</b> ' + name + '<extra></extra>' }],
    { ...base, margin: { l: 56, r: 12, t: 8, b: 36 }, hovermode: 'x', showlegend: false,
      xaxis: { color: muted, gridcolor: 'rgba(0,0,0,0)', showspikes: true, spikecolor: muted, spikethickness: 1, spikedash: 'dot' },
      yaxis: { color: muted, gridcolor: grid, rangemode: 'tozero', separatethousands: true } }, { ...cfg, displayModeBar: false });
  area('papers-cum', d.years, d.papers_cum, 'papers', '#ff4d62');
  area('cites-cum', d.years, d.cites_cum, 'citations', '#e8b04b');
  if (d.history.length > 1) area('tracker', d.history.map(h => h.d), d.history.map(h => h.c), 'citations', '#ff8a97');
  else { document.getElementById('tracker').innerHTML = `<p class="note" style="padding:40px 10px">Daily tracking started on ${d.history[0] ? d.history[0].d : 'the first run'} (${d.history[0] ? fmt(d.history[0].c) : ''} citations). This chart fills in as each day's snapshot is recorded.</p>`; }

  // 4. Most-cited table: the accessible table view
  const tb = document.querySelector('#top-table tbody');
  d.points.slice().sort((a, b) => b.c - a.c).slice(0, 12).forEach(p => {
    const tr = document.createElement('tr'); tr.innerHTML = `<td><a href="${p.u}" target="_blank" rel="noopener">${p.t}</a></td><td>${p.y}</td><td class="num">${fmt(p.c)}</td>`; tb.appendChild(tr); });
  if (d.altmetric_total) document.getElementById('alt-note').textContent = `Total Altmetric attention score across all papers: ${fmt(d.altmetric_total)}.`;
})();

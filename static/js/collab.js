/* Collaborators: 3D globe of partner countries and a 3D co-author network.
   Data: /static/data/collab.json, rebuilt daily from PubMed affiliations. */
(async () => {
  const d = await (await fetch('/static/data/collab.json')).json();
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const max = Math.max(...d.countries.filter(c => c.name !== 'United Kingdom').map(c => c.papers));
  const frac = n => Math.log(1 + n) / Math.log(1 + max);
  const warm = t => `rgba(${255},${Math.round(70 + 150 * t)},${Math.round(80 - 30 * t)},`;

  /* ---------- Globe ---------- */
  const gEl = document.getElementById('globe');
  if (gEl && window.Globe) {
    const abroad = d.countries.filter(c => c.name !== 'United Kingdom');
    const arcs = abroad.map(c => ({ startLat: d.home.lat, startLng: d.home.lng, endLat: c.lat, endLng: c.lng, c }));
    const pts = d.countries.map(c => ({ ...c, home: c.name === 'United Kingdom' }));
    const globe = Globe()(gEl)
      .backgroundColor('rgba(0,0,0,0)')
      .globeImageUrl('https://unpkg.com/three-globe/example/img/earth-night.jpg')
      .bumpImageUrl('https://unpkg.com/three-globe/example/img/earth-topology.png')
      .showAtmosphere(true).atmosphereColor('#ff4d62').atmosphereAltitude(.18)
      .arcsData(arcs)
      .arcColor(a => [warm(frac(a.c.papers)) + '0.25)', warm(frac(a.c.papers)) + '0.95)'])
      .arcStroke(a => .25 + 1.6 * frac(a.c.papers))
      .arcAltitudeAutoScale(.45)
      .arcDashLength(.45).arcDashGap(.15).arcDashAnimateTime(a => 4200 - 2400 * frac(a.c.papers))
      .arcLabel(a => `<b>${a.c.name}</b><br>${a.c.papers} shared paper${a.c.papers > 1 ? 's' : ''}`)
      .pointsData(pts).pointLat('lat').pointLng('lng')
      .pointColor(p => p.home ? '#ffffff' : '#e8b04b')
      .pointAltitude(p => p.home ? .02 : .01 + .12 * frac(p.papers))
      .pointRadius(p => p.home ? .9 : .35 + .9 * frac(p.papers))
      .pointLabel(p => `<b>${p.name}</b><br>${p.papers} paper${p.papers > 1 ? 's' : ''}${p.home ? ' (home)' : ''}`)
      .ringsData([d.home]).ringColor(() => t => `rgba(255,77,98,${1 - t})`).ringMaxRadius(6).ringPropagationSpeed(2.5).ringRepeatPeriod(1100)
      .labelsData([{ ...d.home, text: 'Norwich' }]).labelText('text').labelSize(1.1).labelDotRadius(.4).labelColor(() => '#ffffff').labelResolution(2);
    globe.pointOfView({ lat: 35, lng: 30, altitude: 1.75 });
    const ctl = globe.controls(); ctl.autoRotate = !reduce; ctl.autoRotateSpeed = .55; ctl.enableZoom = false;
    const size = () => { globe.width(gEl.clientWidth); globe.height(gEl.clientHeight); };
    size(); addEventListener('resize', size);
  }

  /* ---------- Co-author network ---------- */
  const nEl = document.getElementById('network');
  if (nEl && window.ForceGraph3D) {
    // colour by country: fixed order, validated categorical slots; everything else grey
    const order = ['United Kingdom', 'Netherlands', 'Singapore', 'United States', 'Germany', 'Switzerland', 'Italy', 'Sweden'];
    const pal = ['#e66767', '#3987e5', '#c98500', '#199e70', '#9085e9', '#d55181', '#0ca30c', '#d95926'];
    const col = c => pal[order.indexOf(c)] || '#8a7f80';
    const lg = document.getElementById('net-legend');
    const present = order.filter(c => d.nodes.some(n => n.country === c));
    lg.innerHTML = present.map(c => `<span><i style="background:${col(c)}"></i>${c} (${d.nodes.filter(n => n.country === c).length})</span>`).join('') +
      (d.nodes.some(n => !order.includes(n.country)) ? `<span><i style="background:#8a7f80"></i>Other</span>` : '');
    const maxP = Math.max(...d.nodes.map(n => n.papers));
    const g = ForceGraph3D()(nEl)
      .backgroundColor('rgba(0,0,0,0)')
      .graphData({ nodes: d.nodes.map(n => ({ ...n })), links: d.links.map(l => ({ ...l })) })
      .nodeLabel(n => `<b>${n.id}</b><br>${n.papers} papers with the lab${n.country ? ' · ' + n.country : ''}`)
      .nodeVal(n => 1 + 30 * (n.papers / maxP))
      .nodeColor(n => n.id.startsWith('Garg P') ? '#ffffff' : col(n.country))
      .nodeOpacity(.95).nodeResolution(14)
      .linkWidth(l => Math.min(3, .2 + l.value / 8)).linkOpacity(.18).linkColor(() => '#ff8a97')
      .linkDirectionalParticles(l => (l.value > 6 ? 1 : 0)).linkDirectionalParticleWidth(1.2).linkDirectionalParticleColor(() => '#ffd27a')
      .d3VelocityDecay(.3).warmupTicks(60).cooldownTicks(120)
      .enableNodeDrag(false);
    g.d3Force('charge').strength(-70);
    g.onEngineStop(() => g.zoomToFit(600, 40));
    const size = () => { g.width(nEl.clientWidth); g.height(nEl.clientHeight); };
    size(); addEventListener('resize', size);
    if (!reduce) { let a = 0; setInterval(() => { a += .0025; const r = 520; g.cameraPosition({ x: r * Math.sin(a), z: r * Math.cos(a) }); }, 40); }
  }
})();

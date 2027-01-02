/* Collaborators: a rotating 3D globe in space and a Europe close-up, both coloured on one
   rainbow scale by shared papers (violet/blue = few, red = most; grey = none).
   Data: /static/data/collab.json (rebuilt daily from PubMed affiliations) and
   world-atlas country outlines. */
(async () => {
  // d3, topojson and globe.gl load only when the globe or the Europe map comes near the screen
  const target = document.querySelector('#globe, #europemap');
  if (target && 'IntersectionObserver' in window) await new Promise(resolve => {
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); resolve(); } }, { rootMargin: '600px' });
    io.observe(target);
  });
  const load = src => new Promise((resolve, reject) => { const s = document.createElement('script'); s.src = src; s.onload = resolve; s.onerror = reject; document.head.appendChild(s); });
  await Promise.all([load('https://cdn.jsdelivr.net/npm/d3@7'), load('https://cdn.jsdelivr.net/npm/topojson-client@3')]);
  await load('https://cdn.jsdelivr.net/npm/globe.gl@2').catch(() => {});
  const d = await (await fetch('/static/data/collab.json')).json();
  const world = await (await fetch('https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json')).json();
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fmt = n => n.toLocaleString('en-GB');
  const alias = { 'United States of America': 'United States' };
  const byName = Object.fromEntries(d.countries.map(c => [c.name, c]));
  const partners = d.countries.filter(c => c.name !== 'United Kingdom');
  const max = Math.max(...partners.map(c => c.papers));             // scale is set by partner countries; the UK is home
  const t = n => Math.log(1 + n) / Math.log(1 + max);
  // rainbow: violet-blue for one paper through green and yellow to red for the most
  const rainbow = n => d3.interpolateTurbo(0.1 + 0.88 * t(n));
  const ZERO = '#6b7280';
  const instOf = name => d.institutions.filter(i => i.country === name).slice(0, 3);
  const countries = topojson.feature(world, world.objects.countries).features;
  countries.forEach(f => { f.c = byName[alias[f.properties.name] || f.properties.name]; });
  const HOME = '#f8f1e4';   // the UK: home of the lab, shown apart from the scale
  const colourOf = f => !f.c ? ZERO : (f.c.name === 'United Kingdom' ? HOME : rainbow(f.c.papers));

  // legend (shared by globe and Europe map)
  const ticks = [1, 3, 10, 30, max].filter((v, i, a) => v <= max && a.indexOf(v) === i);
  const stops = d3.range(0, 1.0001, 0.1).map(k => d3.interpolateTurbo(0.1 + 0.88 * k)).join(',');
  document.querySelectorAll('.rainbow-key').forEach(el => {
    el.innerHTML = `<span class="lbl">Shared papers</span><div class="bar" style="background:linear-gradient(90deg,${stops})">` +
      ticks.map(v => `<em style="left:${100 * t(v)}%">${v}</em>`).join('') + `</div><span class="zero"><i></i>No shared papers <i class="home"></i>UK, home of the lab</span>`;
  });

  /* ---------- Globe ---------- */
  const el = document.getElementById('globe');
  let globe = null;
  if (el && window.Globe) {
    const home = { lat: d.home.lat, lng: d.home.lng };
    const tiny = partners.filter(c => !countries.some(f => f.c && f.c.name === c.name));   // e.g. Singapore
    globe = Globe()(el)
      .backgroundImageUrl('/static/img/night-sky.jpg')
      .showAtmosphere(true).atmosphereColor('#7cc4ff').atmosphereAltitude(.22)
      .polygonsData(countries)
      .polygonCapColor(colourOf)
      .polygonSideColor(f => f.c ? 'rgba(255,255,255,.18)' : 'rgba(0,0,0,.15)')
      .polygonStrokeColor(() => 'rgba(255,255,255,.75)')
      .polygonAltitude(f => f.c ? 0.012 + 0.05 * t(f.c.papers) : 0.006)
      .polygonLabel(f => {
        const c = f.c, name = f.properties.name;
        if (!c) return `<div class="gtip"><b>${name}</b><span>No shared papers yet</span></div>`;
        const ins = instOf(c.name).map(i => `<li>${i.name}</li>`).join('');
        return `<div class="gtip"><b>${c.name}</b><span>${c.name === 'United Kingdom' ? 'Home of the 4D Lab · ' : ''}${fmt(c.papers)} shared paper${c.papers > 1 ? 's' : ''}</span>${ins ? `<ul>${ins}</ul>` : ''}</div>`;
      })
      .onPolygonClick(f => f.c && focus(f.c.name, true))
      .onPolygonHover(f => globe.polygonAltitude(p => p === f ? 0.09 : (p.c ? 0.012 + 0.05 * t(p.c.papers) : 0.006)))
      .polygonsTransitionDuration(300)
      // arcs from Norwich, coloured on the same scale
      .arcsData(partners.map(c => ({ startLat: home.lat, startLng: home.lng, endLat: c.lat, endLng: c.lng, c })))
      .arcColor(a => ['rgba(255,255,255,.85)', rainbow(a.c.papers)])
      .arcStroke(a => .25 + 1.1 * t(a.c.papers)).arcAltitudeAutoScale(.42)
      .arcDashLength(.5).arcDashGap(.15).arcDashAnimateTime(a => 4000 - 2000 * t(a.c.papers))
      // markers for partners too small to show as a country outline (Singapore)
      .pointsData(tiny).pointLat('lat').pointLng('lng').pointColor(c => rainbow(c.papers))
      .pointAltitude(c => .02 + .1 * t(c.papers)).pointRadius(.9)
      .pointLabel(c => `<div class="gtip"><b>${c.name}</b><span>${fmt(c.papers)} shared papers</span></div>`)
      // labels on the globe for the main partners and Norwich
      .labelsData([{ lat: home.lat, lng: home.lng, text: 'Norwich', home: true }].concat(partners.slice(0, 10).map(c => ({ lat: c.lat, lng: c.lng, text: `${c.name} ${c.papers}` }))))
      .labelText('text').labelSize(l => l.home ? 1.3 : 0.95).labelDotRadius(l => l.home ? .55 : .3)
      .labelColor(l => l.home ? '#ffffff' : 'rgba(255,255,255,.92)').labelAltitude(.07).labelResolution(3)
      .ringsData([home]).ringColor(() => k => `rgba(255,255,255,${1 - k})`).ringMaxRadius(5).ringPropagationSpeed(2.5).ringRepeatPeriod(1300);
    // brighter ocean than the default dark globe
    const mat = globe.globeMaterial();
    mat.color.set('#1f5fae'); mat.emissive.set('#0d2f66'); mat.emissiveIntensity = 0.55; mat.shininess = 12;
    globe.pointOfView({ lat: 42, lng: 10, altitude: 2.1 });
    const ctl = globe.controls(); ctl.autoRotate = !reduce; ctl.autoRotateSpeed = 0.6; ctl.enableZoom = true;
    const size = () => { globe.width(el.clientWidth); globe.height(el.clientHeight); };
    size(); addEventListener('resize', size);
  }

  /* ---------- Europe close-up (same scale) ---------- */
  const svg = d3.select('#europemap');
  const W = +svg.attr('data-w'), H = +svg.attr('data-h');
  svg.attr('viewBox', `0 0 ${W} ${H}`);
  const proj = d3.geoMercator().center([9, 50]).scale(W * 1.3).translate([W / 2, H / 2]);
  const path = d3.geoPath(proj);
  svg.append('rect').attr('width', W).attr('height', H).attr('fill', '#123a72');
  const land = svg.append('g').selectAll('path').data(countries).join('path').attr('d', path)
    .attr('fill', colourOf).attr('stroke', 'rgba(255,255,255,.8)').attr('stroke-width', .7)
    .style('cursor', f => f.c ? 'pointer' : 'default').on('click', (e, f) => f.c && focus(f.c.name, true));
  land.append('title').text(f => f.c ? `${f.c.name}: ${f.c.papers} shared paper${f.c.papers > 1 ? 's' : ''}` : `${f.properties.name}: no shared papers`);
  const eu = d.countries.filter(c => c.lng > -12 && c.lng < 32 && c.lat > 35 && c.lat < 66);
  const lab = svg.append('g');
  lab.selectAll('text').data(eu).join('text').attr('class', 'eu-label')
    .attr('x', c => proj([c.lng, c.lat])[0]).attr('y', c => proj([c.lng, c.lat])[1]).attr('text-anchor', 'middle')
    .text(c => c.name === 'United Kingdom' ? 'UK (home)' : `${c.name} ${c.papers}`);
  const [nx, ny] = proj([d.home.lng, d.home.lat]);
  svg.append('circle').attr('cx', nx).attr('cy', ny).attr('r', 4).attr('fill', '#fff').attr('stroke', '#c8102e').attr('stroke-width', 2);

  /* ---------- Spotlight, chips and partner cards ---------- */
  const card = document.getElementById('spot');
  const order = partners.slice(0, 8).map(c => c.name);
  let i = 0, timer = null;
  function focus(name, manual) {
    const c = byName[name]; if (!c) return;
    const ins = instOf(name).map(x => `<li>${x.name}<span>${x.papers} papers</span></li>`).join('');
    card.innerHTML = `<span class="eyebrow">Spotlight</span><h3><i style="background:${rainbow(c.papers)}"></i>${name}</h3><p class="big">${fmt(c.papers)}<small> shared papers</small></p>${ins ? `<ul>${ins}</ul>` : ''}`;
    land.attr('stroke', f => f.c && f.c.name === name ? '#ffffff' : 'rgba(255,255,255,.8)').attr('stroke-width', f => f.c && f.c.name === name ? 2.6 : .7);
    land.filter(f => f.c && f.c.name === name).raise();
    document.querySelectorAll('#map-chips button').forEach(b => b.classList.toggle('on', b.dataset.n === name));
    if (manual) {
      if (timer) { clearInterval(timer); timer = null; }
      if (globe) { globe.controls().autoRotate = false; globe.pointOfView({ lat: c.lat, lng: c.lng, altitude: 1.7 }, 1200);
        setTimeout(() => { if (!reduce) globe.controls().autoRotate = true; }, 6000); }
    }
  }
  const chips = document.getElementById('map-chips');
  chips.innerHTML = order.map(n => `<button class="chip" data-n="${n}">${n}</button>`).join('');
  chips.addEventListener('click', e => { const b = e.target.closest('button'); if (b) focus(b.dataset.n, true); });
  if (!reduce) { focus(order[0]); timer = setInterval(() => { i = (i + 1) % order.length; focus(order[i]); }, 4500); }

  document.getElementById('partner-cards').innerHTML = partners.slice(0, 12).map(c => {
    const ins = instOf(c.name).slice(0, 2).map(x => x.name).join(' · ');
    return `<div class="pcard" style="--c:${rainbow(c.papers)}"><b>${fmt(c.papers)}</b><h3>${c.name}</h3>${ins ? `<p>${ins}</p>` : ''}</div>`;
  }).join('');
})();

/* Collaborators: a 3D world map. Partner countries are shaded and carry a column whose
   height is the number of shared papers; arcs run from Norwich to each partner.
   Data: /static/data/collab.json, rebuilt daily from PubMed affiliations. */
(async () => {
  const d = await (await fetch('/static/data/collab.json')).json();
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fmt = n => n.toLocaleString('en-GB');
  const byName = Object.fromEntries(d.countries.map(c => [c.name, c]));
  const alias = { 'United States of America': 'United States', 'Republic of Serbia': 'Serbia' };
  const abroad = d.countries.filter(c => c.name !== 'United Kingdom');
  const max = Math.max(...abroad.map(c => c.papers));
  const t = n => Math.log(1 + n) / Math.log(1 + max);            // 0..1, log so smaller partners stay visible
  const shade = n => `rgba(255,${Math.round(110 + 120 * t(n))},${Math.round(90 - 40 * t(n))},`;

  // simple 2D ranking beside the map: the clearest way to read the numbers
  const list = document.getElementById('country-bars');
  if (list) {
    const top = d.countries.filter(c => c.name !== 'United Kingdom').slice(0, 14), m = top[0].papers;
    list.innerHTML = '<div class="hbars">' + top.map(c => `<div class="hbar"><span>${c.name}</span><div><i style="width:${Math.max(2, 100 * c.papers / m)}%;background:#e8b04b"></i></div><b>${fmt(c.papers)}</b></div>`).join('') + '</div>';
  }

  const el = document.getElementById('globe');
  if (!el || !window.Globe) return;
  const geo = await (await fetch('https://unpkg.com/globe.gl/example/datasets/ne_110m_admin_0_countries.geojson')).json();
  const partner = f => byName[alias[f.properties.ADMIN] || f.properties.ADMIN];
  const globe = Globe()(el)
    .backgroundColor('rgba(0,0,0,0)')
    .globeImageUrl('https://unpkg.com/three-globe/example/img/earth-dark.jpg')
    .showAtmosphere(true).atmosphereColor('#ff4d62').atmosphereAltitude(.2)
    // land: every country outlined, partners shaded and slightly raised
    .polygonsData(geo.features)
    .polygonAltitude(f => partner(f) ? (f.properties.ADMIN === 'United Kingdom' ? .02 : .006 + .02 * t(partner(f).papers)) : .004)
    .polygonCapColor(f => partner(f) ? (f.properties.ADMIN === 'United Kingdom' ? 'rgba(255,255,255,.85)' : shade(partner(f).papers) + '0.85)') : 'rgba(120,70,76,.55)')
    .polygonSideColor(() => 'rgba(255,120,130,.15)')
    .polygonStrokeColor(() => 'rgba(255,190,195,.25)')
    .polygonLabel(f => { const c = partner(f); return c ? `<b>${c.name}</b><br>${fmt(c.papers)} shared paper${c.papers > 1 ? 's' : ''}` : f.properties.ADMIN; })
    // columns: height = shared papers (also covers small countries such as Singapore)
    .pointsData(abroad).pointLat('lat').pointLng('lng')
    .pointAltitude(c => .05 + .6 * (c.papers / max)).pointRadius(c => .45 + .5 * t(c.papers))
    .pointColor(c => shade(c.papers) + '1)').pointResolution(12)
    .pointLabel(c => `<b>${c.name}</b><br>${fmt(c.papers)} shared paper${c.papers > 1 ? 's' : ''}`)
    // arcs from Norwich
    .arcsData(abroad.map(c => ({ startLat: d.home.lat, startLng: d.home.lng, endLat: c.lat, endLng: c.lng, c })))
    .arcColor(a => [shade(a.c.papers) + '0.15)', shade(a.c.papers) + '0.8)']).arcStroke(a => .2 + .9 * t(a.c.papers))
    .arcAltitudeAutoScale(.4).arcDashLength(.5).arcDashGap(.2).arcDashAnimateTime(3500)
    .labelsData([{ ...d.home, text: 'Norwich' }].concat(abroad.slice(0, 6).map(c => ({ lat: c.lat, lng: c.lng, text: `${c.name} ${c.papers}` }))))
    .labelText('text').labelSize(l => l.text === 'Norwich' ? 1.2 : .9).labelDotRadius(.3).labelColor(() => '#ffffff').labelAltitude(.02).labelResolution(2)
    .ringsData([d.home]).ringColor(() => k => `rgba(255,77,98,${1 - k})`).ringMaxRadius(5).ringPropagationSpeed(2.5).ringRepeatPeriod(1200);
  globe.pointOfView({ lat: 40, lng: 20, altitude: 1.9 });
  const ctl = globe.controls(); ctl.autoRotate = !reduce; ctl.autoRotateSpeed = .45; ctl.enableZoom = true;
  const size = () => { globe.width(el.clientWidth); globe.height(el.clientHeight); };
  size(); addEventListener('resize', size);
})();

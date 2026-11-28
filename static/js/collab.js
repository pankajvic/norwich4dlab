/* Collaborators: a bright atlas-style world map (D3, Natural Earth projection).
   Partner countries are shaded by shared papers and labelled; arcs fly from Norwich;
   a spotlight tour steps through the main partners; a Europe close-up shows the crowded
   centre. Data: /static/data/collab.json, rebuilt daily from PubMed affiliations. */
(async () => {
  const d = await (await fetch('/static/data/collab.json')).json();
  const world = await (await fetch('https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json')).json();
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fmt = n => n.toLocaleString('en-GB');
  const alias = { 'United States of America': 'United States' };
  const byName = Object.fromEntries(d.countries.map(c => [c.name, c]));
  const partners = d.countries.filter(c => c.name !== 'United Kingdom');
  const max = Math.max(...partners.map(c => c.papers));
  const t = n => Math.log(1 + n) / Math.log(1 + max);
  const shade = d3.interpolateRgbBasis(['#ffd9c9', '#ff9e7a', '#f2603f', '#c8102e', '#7d0a1d']);
  const instOf = name => d.institutions.filter(i => i.country === name).slice(0, 3);
  const countries = topojson.feature(world, world.objects.countries).features;
  countries.forEach(f => { f.c = byName[alias[f.properties.name] || f.properties.name]; });
  const home = [d.home.lng, d.home.lat];

  const tip = document.getElementById('map-tip');
  if (!tip) return;
  const showTip = (e, c, home) => {
    if (!c) { tip.hidden = true; return; }
    const ins = instOf(c.name).map(i => `<li>${i.name}</li>`).join('');
    tip.innerHTML = `<b>${c.name}</b><span>${home ? 'Home of the 4D Lab · ' : ''}${fmt(c.papers)} shared paper${c.papers > 1 ? 's' : ''}</span>${ins ? `<ul>${ins}</ul>` : ''}`;
    const r = tip.parentElement.getBoundingClientRect();
    tip.style.left = Math.max(0, Math.min(r.width - 260, e.clientX - r.left + 14)) + 'px';
    tip.style.top = (e.clientY - r.top + 14) + 'px';
    tip.hidden = false;
  };

  function draw(svgId, projection, { labels = 'all', small = false } = {}) {
    const svg = d3.select('#' + svgId);
    const width = +svg.attr('data-w'), height = +svg.attr('data-h');   // fixed drawing size; CSS scales it
    svg.attr('viewBox', `0 0 ${width} ${height}`).attr('preserveAspectRatio', 'xMidYMid meet').selectAll('*').remove();
    if (small) projection.center([7.5, 49.5]).scale(width * 1.3).translate([width / 2, height / 2]);
    else projection.fitExtent([[6, 6], [width - 6, height - 6]], { type: 'Sphere' });
    const path = d3.geoPath(projection);
    const defs = svg.append('defs');
    const glow = defs.append('filter').attr('id', svgId + '-glow');
    glow.append('feGaussianBlur').attr('stdDeviation', 3).attr('result', 'b');
    const fm = glow.append('feMerge'); fm.append('feMergeNode').attr('in', 'b'); fm.append('feMergeNode').attr('in', 'SourceGraphic');
    // ocean and graticule
    svg.append('path').datum({ type: 'Sphere' }).attr('d', path).attr('fill', '#dcebf3');
    svg.append('path').datum(d3.geoGraticule10()).attr('d', path).attr('fill', 'none').attr('stroke', '#c4dbe7').attr('stroke-width', .5);
    // land
    const g = svg.append('g');
    g.selectAll('path').data(countries).join('path').attr('d', path)
      .attr('class', f => f.c ? 'land partner' : 'land')
      .attr('fill', f => f.c ? (f.c.name === 'United Kingdom' ? '#3b0d15' : shade(t(f.c.papers))) : '#f4ece2')
      .attr('stroke', '#ffffff').attr('stroke-width', small ? .8 : .5)
      .on('mousemove', (e, f) => showTip(e, f.c, f.c && f.c.name === 'United Kingdom'))
      .on('mouseleave', () => { tip.hidden = true; })
      .on('click', (e, f) => f.c && spotlight(f.c.name, true));
    // arcs from Norwich: curved, width by papers, with a travelling pulse
    const arcs = svg.append('g');
    const arcPath = c => {
      const [x0, y0] = projection(home), [x1, y1] = projection([c.lng, c.lat]);
      const mx = (x0 + x1) / 2, my = (y0 + y1) / 2, dx = x1 - x0, dy = y1 - y0, L = Math.hypot(dx, dy);
      const lift = Math.min(160, L * 0.32);
      return `M${x0},${y0} Q${mx - dy / L * lift},${my + dx / L * lift - lift * .2} ${x1},${y1}`;
    };
    const visible = partners.filter(c => { const p = projection([c.lng, c.lat]); return p && p[0] > 0 && p[0] < width && p[1] > 0 && p[1] < height; });
    arcs.selectAll('path.arc').data(visible).join('path').attr('class', 'arc').attr('d', arcPath)
      .attr('fill', 'none').attr('stroke', c => shade(.55 + .45 * t(c.papers))).attr('stroke-opacity', .55)
      .attr('stroke-width', c => (small ? .8 : 1) + 3.2 * t(c.papers)).attr('stroke-linecap', 'round');
    if (!reduce) arcs.selectAll('circle.pulse').data(visible).join('circle').attr('class', 'pulse').attr('r', small ? 2 : 3)
      .attr('fill', '#fff').attr('filter', `url(#${svgId}-glow)`)
      .each(function (c, i) {
        const el = d3.select(this), p = arcPath(c), tmp = svg.append('path').attr('d', p).attr('visibility', 'hidden'), len = tmp.node().getTotalLength();
        const loop = () => el.attr('opacity', 1).transition().delay((i % 6) * 350).duration(2400 - 1200 * t(c.papers)).ease(d3.easeCubicInOut)
          .attrTween('transform', () => k => { const q = tmp.node().getPointAtLength(k * len); return `translate(${q.x},${q.y})`; })
          .on('end', loop);
        loop();
      });
    // bubbles (also for small countries such as Singapore that have no outline at this scale)
    const bub = svg.append('g');
    bub.selectAll('circle').data(visible).join('circle')
      .attr('cx', c => projection([c.lng, c.lat])[0]).attr('cy', c => projection([c.lng, c.lat])[1])
      .attr('r', c => (small ? 3 : 3.5) + (small ? 9 : 13) * t(c.papers)).attr('fill', c => shade(t(c.papers))).attr('fill-opacity', .85)
      .attr('stroke', '#fff').attr('stroke-width', 1.5).style('cursor', 'pointer')
      .on('mousemove', (e, c) => showTip(e, c)).on('mouseleave', () => { tip.hidden = true; }).on('click', (e, c) => spotlight(c.name, true));
    // Norwich
    const [hx, hy] = projection(home);
    const hg = svg.append('g').attr('transform', `translate(${hx},${hy})`);
    if (!reduce) hg.append('circle').attr('r', 6).attr('fill', 'none').attr('stroke', '#c8102e').attr('stroke-width', 2)
      .call(s => { const ping = () => s.attr('r', 6).attr('opacity', 1).transition().duration(1600).attr('r', small ? 18 : 26).attr('opacity', 0).on('end', ping); ping(); });
    hg.append('circle').attr('r', 5.5).attr('fill', '#c8102e').attr('stroke', '#fff').attr('stroke-width', 2);
    hg.append('text').attr('x', small ? -8 : 9).attr('y', small ? -10 : -9).attr('text-anchor', small ? 'end' : 'start').attr('class', 'map-label home').text(small ? 'Norwich' : 'Norwich 4D Lab');
    // labels: partner countries with counts; a few large countries for orientation
    const lab = svg.append('g');
    // on the world map, European partners are labelled in the close-up instead
    const inEurope = c => c.lng > -12 && c.lng < 32 && c.lat > 35 && c.lat < 66;
    const show = small ? visible : visible.filter(c => !inEurope(c));
    lab.selectAll('text.p').data(show).join('text').attr('class', 'map-label')
      .attr('x', c => projection([c.lng, c.lat])[0]).attr('y', c => projection([c.lng, c.lat])[1] - ((small ? 6 : 8) + (small ? 9 : 13) * t(c.papers)))
      .attr('text-anchor', 'middle').text(c => `${c.name} ${c.papers}`)
      .style('font-size', c => small ? '11px' : (11 + 4 * t(c.papers)) + 'px');
    if (!small) {
      const orient = [['Russia', 95, 62], ['Brazil', -52, -10], ['Africa', 20, 5], ['Pacific Ocean', -150, 5], ['Atlantic Ocean', -38, 22], ['Indian Ocean', 78, -25]];
      orient.push(['Europe: see close-up', 14, 70]);
      lab.selectAll('text.o').data(orient).join('text').attr('class', 'map-label faint')
        .attr('x', o => projection([o[1], o[2]])[0]).attr('y', o => projection([o[1], o[2]])[1]).attr('text-anchor', 'middle').text(o => o[0]);
    }
    return { svg, g, projection, path };
  }

  const main = draw('worldmap', d3.geoNaturalEarth1());
  const eu = draw('europemap', d3.geoMercator(), { small: true });

  // spotlight tour: step through the main partners; clicking a country or chip stops the tour on it
  const card = document.getElementById('spot');
  const order = partners.slice(0, 8).map(c => c.name);
  let i = 0, timer = null;
  function spotlight(name, manual) {
    const c = byName[name]; if (!c) return;
    [main, eu].forEach(m => m.g.selectAll('path').classed('dim', f => !(f.c && (f.c.name === name || f.c.name === 'United Kingdom'))));
    const ins = instOf(name).map(x => `<li>${x.name}<span>${x.papers} papers</span></li>`).join('');
    card.innerHTML = `<span class="eyebrow">Spotlight</span><h3>${name}</h3><p class="big">${fmt(c.papers)}<small> shared papers</small></p>${ins ? `<ul>${ins}</ul>` : ''}`;
    document.querySelectorAll('#map-chips button').forEach(b => b.classList.toggle('on', b.dataset.n === name));
    if (manual && timer) { clearInterval(timer); timer = null; }
  }
  const chips = document.getElementById('map-chips');
  chips.innerHTML = order.map(n => `<button class="chip" data-n="${n}">${n}</button>`).join('') + '<button class="chip" data-n="">All</button>';
  chips.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return;
    if (!b.dataset.n) { [main, eu].forEach(m => m.g.selectAll('path').classed('dim', false)); card.innerHTML = defaultCard; chips.querySelectorAll('button').forEach(x => x.classList.remove('on')); if (timer) clearInterval(timer), timer = null; return; }
    spotlight(b.dataset.n, true); });
  const defaultCard = card.innerHTML;
  if (!reduce) { spotlight(order[0]); timer = setInterval(() => { i = (i + 1) % order.length; spotlight(order[i]); }, 4200); }

  // partner cards (replace the bar chart)
  document.getElementById('partner-cards').innerHTML = partners.slice(0, 12).map(c => {
    const ins = instOf(c.name).slice(0, 2).map(x => x.name).join(' · ');
    return `<div class="pcard" style="--c:${shade(t(c.papers))}"><b>${fmt(c.papers)}</b><h3>${c.name}</h3>${ins ? `<p>${ins}</p>` : ''}</div>`;
  }).join('');
})();

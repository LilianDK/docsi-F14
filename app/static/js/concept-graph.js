/* Begriffsmodell als Graph: Punkte sind Begriffe, Linien ihre Beziehungen. Dasselbe steht als Tabelle daneben, siehe concepts.js. */
const ConceptGraph = (() => {
  const { esc } = Links, MOST = 300;
  // Fünf Farben mal drei Formen, damit sich die Arten auch ohne Farbe unterscheiden
  const ink = i => `ink-${i % 5}`, shape = (i, r) => [`<circle r="${r}"/>`, `<rect x="${-r * .9}" y="${-r * .9}" width="${r * 1.8}" height="${r * 1.8}"/>`, `<path d="M0 ${-r * 1.3}L${r * 1.3} 0 0 ${r * 1.3} ${-r * 1.3} 0z"/>`][Math.floor(i / 5) % 3];

  // Begriffe ziehen sich über Beziehungen an und stoßen sich sonst ab. Ohne Zufall: gleiches Modell, gleiches Bild. Was keine Beziehung hat, steht darunter
  function place(all, links) {
    const tied = new Set(links.filter(l => l.source !== l.target).flatMap(l => [l.source, l.target])), at = spread(all.filter(n => tied.has(n.id)), links), rest = all.filter(n => !tied.has(n.id));
    const low = Math.max(-60, ...[...at.values()].map(p => p.y)) + 80, cols = Math.max(4, Math.ceil(Math.sqrt(rest.length * 2)));
    rest.forEach((n, i) => at.set(n.id, { x: (i % cols - (Math.min(cols, rest.length) - 1) / 2) * 150, y: low + Math.floor(i / cols) * 56 }));
    return at;
  }
  function spread(nodes, links) {
    const at = new Map(nodes.map((n, i) => { const a = i * 2.39996, r = 34 * Math.sqrt(i + 1); return [n.id, { x: r * Math.cos(a), y: r * Math.sin(a), dx: 0, dy: 0 }]; }));
    const all = [...at.values()], pairs = links.map(l => [at.get(l.source), at.get(l.target)]).filter(([a, b]) => a !== b), rounds = nodes.length > 150 ? 160 : 320, push = 5200 * Math.min(1, Math.max(.35, 45 / nodes.length));
    for (let round = 0; round < rounds; round++) {
      const heat = 22 * (1 - round / rounds) + 1;
      for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) {
        const a = all[i], b = all[j], x = a.x - b.x || .1, y = (a.y - b.y) * 1.7 || .1, d = x * x + y * y, f = push / d;   // Beschriftungen sind breit, darum senkrecht enger
        a.dx += x * f; a.dy += y * f; b.dx -= x * f; b.dy -= y * f;
      }
      for (const [a, b] of pairs) {
        const x = b.x - a.x, y = b.y - a.y, d = Math.hypot(x, y) || 1, f = (d - 80) / d * .3;
        a.dx += x * f; a.dy += y * f; b.dx -= x * f; b.dy -= y * f;
      }
      for (const p of all) {
        p.dx -= p.x * .05; p.dy -= p.y * .09;
        const d = Math.hypot(p.dx, p.dy) || 1, step = Math.min(d, heat);
        p.x += p.dx / d * step; p.y += p.dy / d * step; p.dx = p.dy = 0;
      }
    }
    return at;
  }

  /* model: { concepts, links, kinds }, chosen: id oder null (dann alles), name/verb: Bezeichnung in der gewählten Sprache
     Liefert { html, cut }, cut: so viele Begriffe passen nicht mehr ins Bild */
  function draw(model, chosen, name, verb, zoom) {
    const degree = new Map();
    for (const l of model.links) for (const id of [l.source, l.target]) degree.set(id, (degree.get(id) || 0) + 1);
    let nodes = model.concepts, links = model.links;
    if (chosen) {   // der Begriff und alles, was direkt mit ihm zu tun hat
      const near = new Set([chosen, ...links.filter(l => l.source === chosen || l.target === chosen).flatMap(l => [l.source, l.target])]);
      nodes = nodes.filter(n => near.has(n.id)); links = links.filter(l => near.has(l.source) && near.has(l.target));
    }
    const total = nodes.length;
    nodes = [...nodes].sort((a, b) => (b.id === chosen) - (a.id === chosen) || (degree.get(b.id) || 0) - (degree.get(a.id) || 0) || (a.id < b.id ? -1 : 1)).slice(0, MOST);
    const there = new Set(nodes.map(n => n.id));
    links = links.filter(l => there.has(l.source) && there.has(l.target));
    const at = place(nodes, links), xs = [...at.values()].map(p => p.x), ys = [...at.values()].map(p => p.y);
    const box = [Math.min(...xs) - 110, Math.min(...ys) - 40, 0, 0];
    box[2] = Math.max(560, Math.max(...xs) + 110 - box[0]); box[3] = Math.max(300, Math.max(...ys) + 50 - box[1]);
    const kinds = new Map(model.kinds.map((k, i) => [k.id, i])), few = nodes.length <= 60, middle = nodes[0]?.id;
    const line = l => {
      const a = at.get(l.source), b = at.get(l.target), x = (a.x + b.x) / 2, y = (a.y + b.y) / 2, d = Math.hypot(b.x - a.x, b.y - a.y) || 1, back = 11 / d;
      if (l.source === l.target) return "";
      return `<g class="glink${l.confirmed ? "" : " open"}"><path d="M${a.x.toFixed(1)} ${a.y.toFixed(1)}L${(b.x - (b.x - a.x) * back).toFixed(1)} ${(b.y - (b.y - a.y) * back).toFixed(1)}" marker-end="url(#garrow)"/>
        ${chosen && nodes.length <= 30 ? `<text x="${x.toFixed(1)}" y="${(y - 3).toFixed(1)}">${esc(verb(l))}</text>` : ""}</g>`;
    };
    const node = n => {
      const p = at.get(n.id), big = few || (degree.get(n.id) || 0) > 3;
      return `<g class="gnode ${ink(kinds.get(n.kind) ?? 0)}${n.id === chosen ? " on" : ""}${n.confirmed ? "" : " open"}${big ? "" : " quiet"}" id="gnode-${n.id}" data-id="${n.id}" role="button" tabindex="${n.id === middle ? 0 : -1}" aria-pressed="${n.id === chosen}" aria-label="${esc(name(n))}, ${T("Beziehungen: {n}", { n: degree.get(n.id) || 0 })}" transform="translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})">
        <rect class="gring" x="-14" y="-14" width="28" height="28"/>${shape(kinds.get(n.kind) ?? 0, n.id === chosen ? 9 : 6)}<text y="21">${esc(name(n))}</text></g>`;
    };
    return { cut: total - nodes.length, html: nodes.length ? `<svg class="graph" viewBox="${box.map(v => v.toFixed(0)).join(" ")}" style="width:${Math.round(box[2] * zoom)}px" data-width="${Math.round(box[2])}" role="group" aria-label="${T("Begriffe und ihre Beziehungen")}">
      <defs><marker id="garrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 8 4 0 8z"/></marker></defs>${links.map(line).join("")}${nodes.map(node).join("")}</svg>` : "" };
  }

  // Pfeiltasten: zum nächsten Punkt in dieser Richtung. Tab verlässt den Graphen
  function move(e) {
    const dir = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key], here = e.target.closest?.(".gnode");
    if (!dir || !here) return;
    e.preventDefault();
    const mid = el => { const r = el.querySelector(".gring").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }, [x, y] = mid(here);
    let best, least = Infinity;
    for (const el of here.parentNode.querySelectorAll(".gnode")) {
      const [a, b] = mid(el), ahead = (a - x) * dir[0] + (b - y) * dir[1], aside = Math.abs((a - x) * dir[1]) + Math.abs((b - y) * dir[0]);
      if (el !== here && ahead > 2 && ahead + 2 * aside < least) { best = el; least = ahead + 2 * aside; }
    }
    if (best) { here.tabIndex = -1; best.tabIndex = 0; best.focus(); }
  }
  return { draw, move, ink, shape };
})();

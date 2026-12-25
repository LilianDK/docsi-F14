/* Pixel-Dackel: läuft über die ganze Oberfläche und legt sich auf Kanten von Leisten, Büchern und Tabellen.
   Er legt sich nie auf Text oder Knöpfe und nimmt keine Klicks an. „Sitz!“ in der Kopfzeile hält ihn an, beim Tippen wartet er unten am Rand. */
{
  const { PAL, HEAD, TAIL, BODY, LEGS, LIE } = DACKEL;
  const mix = tail => HEAD.map((r, y) => (tail[y] || "").padEnd(6, ".") + r.slice(6));
  const frame = (rows, cls) => `<g class="${cls}">${Pixel.rects(rows, PAL, 14 - rows.length)}</g>`;
  const el = document.createElement("div");
  el.id = "dackel"; el.setAttribute("aria-hidden", "true");
  el.innerHTML = `<svg viewBox="0 0 32 14" shape-rendering="crispEdges">${frame([...mix(TAIL[0]), ...BODY, ...LEGS[0]], "a")}${frame([...mix(TAIL[1]), ...BODY, ...LEGS[1]], "b")}${frame([...mix(TAIL[1]), ...BODY, ...LIE], "c")}${frame([...mix(TAIL[0]), ...BODY, ...LIE], "d")}</svg>`;
  document.body.append(el);

  const btn = document.getElementById("sit"), still = matchMedia("(prefers-reduced-motion: reduce)"), SPEED = 60;
  const EDGES = ".topbar, .version, .rbar, .releases li, .book, .pager, .scroll, .note, .prompt";
  const BUSY = "button, a, input, textarea, select, p, li, td, th, pre, .copy, h1, h2, h3, h4, .thread, .note";
  let pos = { x: innerWidth * .6, y: innerHeight }, timer, way, sit = still.matches;
  try { const s = localStorage.getItem("docsi-sit"); if (s) sit = s === "1"; } catch {}

  const typing = () => !!document.activeElement?.matches("textarea, input, [contenteditable=true]");
  // Frei heißt: Dort, wo er liegen würde, stehen weder Text noch Bedienelemente
  const free = p => [.05, .35, .65, .95].every(a => [.15, .5, .85].every(b =>
    !document.elementFromPoint(p.x + el.offsetWidth * a, p.y - el.offsetHeight * b)?.closest(BUSY)));
  function ground() {
    const wide = innerWidth - el.offsetWidth;
    for (let i = 0; i < 12; i++) { const p = { x: Math.random() * wide, y: innerHeight }; if (free(p)) return p; }
    return { x: wide, y: innerHeight };
  }
  const put = (p, right) => { pos = p; el.style.transform = `translate(${p.x}px, ${p.y - el.offsetHeight}px) scaleX(${right ? 1 : -1})`; };
  // Ziel: irgendwo auf einer sichtbaren Kante oder unten am Rand
  function target() {
    if (typing()) return ground();
    const spots = [...document.querySelectorAll(EDGES)].map(e => {
      const r = e.getBoundingClientRect(), low = e.matches(".topbar, .version, .rbar");
      return { l: r.left, r: r.right - el.offsetWidth, y: low ? r.bottom : r.top };
    }).filter(s => s.r > s.l && s.y > 60 && s.y < innerHeight);
    if (!spots.length || Math.random() < .2) return ground();
    for (let i = 0; i < 12; i++) {
      const s = spots[Math.floor(Math.random() * spots.length)], p = { x: s.l + Math.random() * (s.r - s.l), y: s.y };
      if (free(p)) return p;
    }
    return ground();
  }
  async function roam() {
    clearTimeout(timer);
    if (sit || document.hidden) return;
    const to = target(), from = pos, right = to.x > from.x;
    el.classList.add("walk");
    put(to, right);
    const s = right ? 1 : -1, h = el.offsetHeight, at = p => ({ transform: `translate(${p.x}px, ${p.y - h}px) scaleX(${s})` });
    way = el.animate([at(from), at(to)], Math.max(300, Math.hypot(to.x - from.x, to.y - from.y) / SPEED * 1000));
    const done = await way.finished.then(() => true, () => false);
    if (!done) return;
    el.classList.remove("walk");
    timer = setTimeout(roam, 2500 + Math.random() * 4500);
  }
  // Anhalten, wo er gerade ist
  function halt() {
    clearTimeout(timer);
    const r = el.getBoundingClientRect(), right = !/scaleX\(-1\)/.test(el.style.transform);
    way?.cancel(); el.classList.remove("walk");
    put({ x: r.left, y: r.bottom }, right);
  }
  const draw = () => { btn.textContent = sit ? T("Dackel: Lauf!") : T("Dackel: Sitz!"); };
  btn.addEventListener("click", () => {
    sit = !sit;
    try { localStorage.setItem("docsi-sit", sit ? "1" : "0"); } catch {}
    draw(); if (sit) halt(); else roam();
  });
  addEventListener("focusin", () => { if (typing() && !sit) { halt(); roam(); } });
  document.addEventListener("visibilitychange", () => { if (sit) return; halt(); if (!document.hidden) roam(); });
  addEventListener("resize", () => { halt(); put({ x: Math.min(pos.x, innerWidth - el.offsetWidth), y: Math.min(pos.y, innerHeight) }, true); if (!sit) timer = setTimeout(roam, 800); });
  put(pos, false); draw();
  if (!sit) timer = setTimeout(roam, 1200);
}

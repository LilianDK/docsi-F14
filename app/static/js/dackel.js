/* Dackel aus feinen Punkten (design/zeichnungen.js): läuft über die ganze Oberfläche und legt sich auf Kanten von Leisten, Büchern und Tabellen.
   Er legt sich nie auf Text oder Knöpfe und nimmt keine Klicks an. „Sitz!“ in der Kopfzeile hält ihn an, beim Tippen wartet er unten am Rand. */
{
  const el = document.createElement("div");
  el.id = "dackel"; el.setAttribute("aria-hidden", "true");
  el.innerHTML = "<canvas></canvas>";
  document.body.append(el);

  // ---------- Zeichnen: erst eine kleine Graufläche mit einem Bildpunkt je Rasterpunkt, daraus werden Punkte ----------
  const canvas = el.firstChild, out = canvas.getContext("2d"), grey = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const ORDER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];                       // Reihenfolge, in der ein Feld aus 4 × 4 Punkten voll wird
  const noise = (x, y) => { const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return n - Math.floor(n); };   // je Stelle immer dieselbe Zufallszahl
  const path = Object.fromEntries([DACKEL.RUMPF.d, ...DACKEL.RUTE, ...DACKEL.KOPF.map(k => k.d), DACKEL.BEIN, ...DACKEL.PFOTEN].map(d => [d, new Path2D(d)]));
  let loose = 0, seen = "";   // loose: 0 gesammelt, 1 Rute und Rücken lösen sich auf
  function paint(time, walking) {
    const ratio = devicePixelRatio || 1, wide = el.offsetWidth, step = Math.max(2, Math.round(1.5 * ratio)), dot = Math.max(1, Math.round(step * .7));
    const W = Math.round(wide * 1.5 * ratio), H = Math.round(wide * .69 * ratio), cols = Math.floor(W / step), rows = Math.floor(H / step), unit = wide * ratio / 100 / step;
    if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; canvas.style.width = `${W / ratio}px`; canvas.style.height = `${H / ratio}px`; grey.canvas.width = cols; grey.canvas.height = rows; }
    const g = grey, left = cols - 100 * unit, top = rows - 46 * unit, base = () => g.setTransform(unit, 0, 0, unit, left, top);
    // Dichte als Helligkeit merken: erst schwarz, dann Weiß in dieser Stärke darüber
    const both = (dark, draw) => { g.fillStyle = g.strokeStyle = "black"; draw(); g.globalAlpha = dark; g.fillStyle = g.strokeStyle = "white"; draw(); g.globalAlpha = 1; };
    const fill = (d, dark) => both(dark, () => g.fill(path[d]));
    const head = k => { if (k.rand) { g.lineWidth = k.rand; both(0, () => g.stroke(path[k.d])); } fill(k.d, k.dunkel); };
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cols, rows);
    const beat = time / 95, down = walking ? Math.sin(beat * 2) * .5 : 9;                     // liegend sinkt der Rumpf ab
    const wag = walking ? Math.sin(beat) > 0 : time % 6000 > 4800 && time % 300 > 150;
    const legs = back => DACKEL.BEINE.forEach(([x, y, dark], i) => {
      if ((i < 2) !== back) return;
      base(); g.translate(x, y); g.rotate(Math.sin(beat + (i === 1 || i === 2 ? Math.PI : 0)) * .42); fill(DACKEL.BEIN, dark);
    });
    if (walking) legs(true);
    base(); g.translate(0, down);
    g.lineCap = "round"; g.lineWidth = DACKEL.RUTE_BREIT; both(.75, () => g.stroke(path[DACKEL.RUTE[+wag]]));
    if (walking) legs(false);
    base(); g.translate(0, down); fill(DACKEL.RUMPF.d, DACKEL.RUMPF.dunkel);
    if (!walking) { base(); g.translate(0, 9); for (const d of DACKEL.PFOTEN) fill(d, .7); }
    base(); g.translate(0, walking ? Math.sin(beat * 2 + 1) * .7 : 11); DACKEL.KOPF.forEach(head);

    const data = g.getImageData(0, 0, cols, rows).data, at = (x, y) => x >= 0 && y >= 0 && x < cols && y < rows && data[(y * cols + x) * 4 + 3] > 110;
    out.clearRect(0, 0, W, H); out.fillStyle = getComputedStyle(el).color;
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      if (!at(x, y)) continue;
      const edge = !at(x - 1, y) || !at(x + 1, y) || !at(x, y - 1) || !at(x, y + 1), u = (x - left) / unit, v = (y - top) / unit, h = noise(x, y);
      // Zum Bauch hin dichter, am Rücken heller. Der Rand steht immer
      const dark = data[(y * cols + x) * 4] / 255 * (.55 + v / 40);
      if (!edge && dark * 16 <= ORDER[(y % 4) * 4 + x % 4] + .5 || dark < .02) continue;
      // Von der Rute bis zur Rückenmitte lösen sich Punkte und verwehen nach hinten, je weiter hinten, desto mehr
      const share = loose * Math.max(0, Math.min(.62, (52 - u) / 60)) * (v < 25 ? 1 : .35);
      if (h >= share) { out.globalAlpha = 1; out.fillRect(x * step, y * step, dot, dot); continue; }
      const t = (time / 1500 + h / share + noise(y, x)) % 1, far = t * loose;
      out.globalAlpha = 1 - t * .85;
      out.fillRect(Math.round(x - far * (14 + 30 * noise(x + 7, y)) * unit) * step, Math.round(y - far * (3 + 13 * noise(x, y + 7)) * unit + Math.sin(time / 260 + x) * far * 1.5) * step, dot, dot);
    }
    out.globalAlpha = 1;
  }
  // Etwa 20 Bilder je Sekunde, solange sich etwas bewegt. Im Sitzen steht das Bild
  let last = 0;
  function tick(time) {
    requestAnimationFrame(tick);
    if (time - last < 50 || document.hidden) return;
    last = time;
    const walking = el.classList.contains("walk") && !still.matches;
    loose = walking ? Math.min(1, loose + .07) : Math.max(0, loose - .06);
    const calm = !walking && !loose && (sit || still.matches), now = `${el.offsetWidth} ${devicePixelRatio} ${getComputedStyle(el).color}`;
    if (calm && seen === now) return;
    seen = calm ? now : "";
    paint(calm ? 0 : time, walking);
  }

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
  const put = (p, right) => { pos = p; el.style.transform = `translate(${p.x}px, ${Math.round(p.y - el.offsetHeight)}px) scaleX(${right ? 1 : -1})`; };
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
    put({ x: Math.round(to.x), y: Math.round(to.y) }, right);
    timer = setTimeout(roam, 2500 + Math.random() * 4500);
  }
  // Anhalten, wo er gerade ist
  function halt() {
    clearTimeout(timer);
    const r = el.getBoundingClientRect(), right = !/scaleX\(-1\)/.test(el.style.transform);
    way?.cancel(); el.classList.remove("walk");
    put({ x: Math.round(r.left), y: Math.round(r.bottom) }, right);   // auf ganzen Bildpunkten sind die Punkte scharf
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
  put(pos, false); draw(); requestAnimationFrame(tick);
  if (!sit) timer = setTimeout(roam, 1200);
}

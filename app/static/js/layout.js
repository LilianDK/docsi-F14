/* Setzt One-Pager und Produktblatt. Der Server speichert nur das Layout (app/layouts.py), gerechnet wird hier.
   Layout.compose() bricht jede Zeile selbst um und liefert fertige Seiten aus Texten, Flächen und Bildern mit festen Orten.
   Vorschau (SVG) und PDF zeichnen genau diese Seiten, deshalb sehen beide gleich aus. Maße in Punkt.
   Bausteine stehen in Lesereihenfolge und füllen Zeile um Zeile des Rasters. Nichts wird abgeschnitten: Was nicht passt, kommt auf eine weitere Seite. */
const Layout = {
  // Dieselben Standardwerte wie in app/api/layouts.py
  DEFAULTS: {"size": "A4", "landscape": false, "top": 16, "right": 16, "bottom": 18, "left": 16, "columns": 6, "gap": 5, "text": "", "accent": "", "tint": "", "paper": "", "heading_font": "lesen", "text_font": "bedienung", "body_size": 9.5, "heading_size": 12, "title_size": 28, "line": 1.35, "header": "", "footer": "", "numbers": false, "background": "", "logo": ""},
  BLOCK: {"source": "", "text": "", "width": 6, "height": 0, "scale": 100, "tone": "", "align": "", "heading": true, "hidden": false, "image": "", "alt": ""},
  KINDS: { title: T("Titel"), claim: T("Kernaussage"), text: T("Text"), benefits: T("Vorteile"), picture: T("Bild"), numbers: T("Zahlen"), quote: T("Zitat"), facts: T("Eckdaten"), contact: T("Kontakt"), logo: T("Logo"), qr: T("QR-Code") },
  SIZES: { A4: [210, 297], A5: [148, 210], LETTER: [215.9, 279.4] },
  FONTS: { lesen: T("Lesetext"), bedienung: T("Bedienung"), roboto: "Roboto" },
  MM: 72 / 25.4,
  get: id => { const { rev, ...x } = Store.data.layouts[id] || {}; return x; },
  // Alle Einstellungen eines Buchs oder Releases, Fehlendes ergänzt
  of(b) {
    const own = b.release ? b.layout : { ...Layout.get(b.id), limit: b.layout.limit, product: b.layout.product };
    return { ...Layout.DEFAULTS, ...own, blocks: (own.blocks || []).map(x => ({ ...Layout.BLOCK, ...x })) };
  },
  standard: () => Object.fromEntries([["text", "text"], ["accent", "link"], ["tint", "tint"], ["paper", "paper"]].map(([k, name]) => [k, Releases.ink(name)])),
  colors(b, l) { const base = { ...Layout.standard(), ...b.release?.look?.colors }; return Object.fromEntries(Object.keys(base).map(k => [k, l[k] || base[k]])); },
  // Kontrast nach WCAG
  contrast(a, b) {
    const lum = hex => { const [r, g, c] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * c; };
    const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05);
  },
  // Schrift auf der Akzentfarbe: Papier oder Textfarbe, was besser lesbar ist
  onAccent: c => Layout.contrast(c.paper, c.accent) >= Layout.contrast(c.text, c.accent) ? c.paper : c.text
};
{
  const { esc } = Links, MM = Layout.MM, pen = document.createElement("canvas").getContext("2d");

  // ---------- Schriften ----------
  // Eigene liegen als pdf-….ttf in design/schriften, Roboto bringt pdfmake mit (vendor/vfs_fonts.js, window.vfs). glyphs: welche Zeichen es in einer Schrift gibt
  const FILES = { lesen: ["pdf-lesen.ttf", "pdf-lesen-fett.ttf"], bedienung: ["pdf-bedienung.ttf", "pdf-bedienung-fett.ttf"], roboto: ["Roboto-Regular.ttf", "Roboto-Medium.ttf", "Roboto-Italic.ttf", "Roboto-MediumItalic.ttf"] };
  const files = {}, glyphs = {}, metrics = {};
  const family = f => "docsi-pdf-" + f;
  const base64 = bytes => { let s = ""; for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode(...bytes.subarray(i, i + 8192)); return btoa(s); };
  function covered(bytes) {   // Tabelle cmap, Formate 4 und 12
    const v = new DataView(bytes.buffer, bytes.byteOffset), out = new Set();
    let at = 0;
    for (let i = 0; i < v.getUint16(4); i++) if (v.getUint32(12 + i * 16) === 0x636d6170) at = v.getUint32(20 + i * 16);
    for (let i = 0; at && i < v.getUint16(at + 2); i++) {
      const t = at + v.getUint32(at + 8 + i * 8), form = v.getUint16(t);
      if (form === 4) { const n = v.getUint16(t + 6); for (let s = 0; s < n; s += 2) { const end = v.getUint16(t + 14 + s), from = v.getUint16(t + 16 + n + s); for (let c = from; c <= end && c < 0xffff; c++) out.add(c); } }
      if (form === 12) for (let g = 0; g < v.getUint32(t + 12); g++) for (let c = v.getUint32(t + 16 + g * 12); c <= v.getUint32(t + 20 + g * 12); c++) out.add(c);
    }
    return out;
  }
  let ready;
  const fonts = () => ready ||= (async () => {
    await Releases.pdfLib();
    for (const [name, list] of Object.entries(FILES)) for (const [i, file] of list.entries()) {
      const bytes = name === "roboto" ? Uint8Array.from(atob(window.vfs[file]), c => c.charCodeAt(0)) : new Uint8Array(await (await fetch("design/schriften/" + file)).arrayBuffer());
      files[file] = window.vfs[file] || base64(bytes);
      const face = new FontFace(family(name), bytes.slice().buffer, { weight: i % 2 ? "700" : "400", style: i > 1 ? "italic" : "normal" });
      document.fonts.add(await face.load());
      if (!i) {
        glyphs[name] = covered(bytes);
        pen.font = `100px "${family(name)}"`;
        const m = pen.measureText("x"); metrics[name] = [m.fontBoundingBoxAscent / 100, m.fontBoundingBoxDescent / 100];
      }
    }
  })().catch(e => { ready = null; throw e; });
  const widths = new Map();
  function width(t, r) {
    const font = `${r.i ? "italic " : ""}${r.b ? "700" : "400"} ${r.size}px "${family(r.font)}"`, key = font + t;
    if (!widths.has(key)) { if (widths.size > 20000) widths.clear(); pen.font = font; widths.set(key, pen.measureText(t).width); }
    return widths.get(key);
  }

  // ---------- Bilder und QR-Codes, vor dem Setzen geladen ----------
  const seen = new Map();   // Bilder ändern sich zu einer Adresse nicht
  const picture = (url, type, ratio) => { const key = url + type + (ratio || ""); if (!seen.has(key)) seen.set(key, Covers.canvas(url, 1800, ratio).then(c => ({ url: c.toDataURL(type, .88), w: c.width, h: c.height }), () => null)); return seen.get(key); };
  const codes = new Map();
  // pdfmake rechnet den Code aus und legt die Felder am Baustein ab: erst der Grund, dann jedes dunkle Feld. Nachbarn werden ein Streifen, sonst blitzen Fugen durch
  function cells({ _canvas: [ground, ...dark], _width: size }) {
    const rects = [];
    for (const { x, y, w, h } of dark) { const last = rects.at(-1); if (last && last.y === y - ground.y && Math.abs(last.x + last.w - (x - ground.x)) < .01) last.w += w; else rects.push({ x: x - ground.x, y: y - ground.y, w, h }); }
    return { size, cell: dark[0].w, rects };
  }
  const code = text => { if (!codes.has(text)) codes.set(text, new Promise(ok => { const node = { qr: text, fit: 100, eccLevel: "M" }; try { pdfMake.createPdf({ content: [node] }).getBuffer(() => ok(node._canvas ? cells(node) : null)); } catch { ok(null); } })); return codes.get(text); };
  const topic = (b, id) => b.chapters.flatMap(c => [c, ...(c.sections || [])]).find(t => t.id === id);
  const title = (b, l) => ((b.release ? b.cover : Covers.get(b.id))?.title || "").trim() || l.product;
  const drawings = t => t ? Diagrams.ofTopic(t) : [];
  Layout.logo = (b, x, l) => { const own = x.image || l.logo; return own === "none" ? "" : own ? Covers.url(b.shelf || b.id, own) : Covers.of(b).logo; };
  Layout.prepare = async b => {
    await fonts();
    const l = Layout.of(b), home = b.shelf || b.id, out = { pics: {}, drawn: new Map(), codes: {}, background: null }, page = size(l);
    for (const x of l.blocks) {
      if (x.hidden) continue;
      const url = x.kind === "logo" ? Layout.logo(b, x, l) : x.kind === "picture" && x.image && x.image !== "none" ? Covers.url(home, x.image) : "";
      if (url) out.pics[x.id] = await picture(url, "image/png");
      if (x.kind === "qr" && x.text.trim()) out.codes[x.text.trim()] = await code(x.text.trim());
      if (x.kind !== "picture" || !x.image) for (const s of drawings(topic(b, x.source))) if (!out.drawn.has(s)) out.drawn.set(s, await Diagrams.png(s, home));
    }
    if (l.background && l.background !== "none") out.background = await picture(Covers.url(home, l.background), "image/jpeg", page.w / page.h);
    return out;
  };

  // ---------- Setzen ----------
  function size(l) { const [w, h] = Layout.SIZES[l.size].map(v => v * MM); return l.landscape ? { w: h, h: w } : { w, h }; }
  // „**Nutzen:** Satz“, „Angabe: Wert“ oder „30 % weniger“ in Kopf und Rest teilen
  const split = item => { const m = /^\*\*(.+?)\*\*\s*:?\s*([^]*)$/.exec(item) || /^([^:\n]{1,60}):\s+([^]+)$/.exec(item) || /^(\S*\d\S*(?:\s?[%€$])?)\s+([^]+)$/.exec(item); return m ? [m[1].replace(/:\s*$/, ""), m[2]] : ["", item]; };

  // Zeilen einer Breite. Gebrochen wird an Leerzeichen, nur zu lange Wörter mitten darin
  function lines(pieces, W, base, missing) {
    const atoms = [[]];   // Wörter aus einem oder mehreren Stücken, " " und "\n" trennen
    for (const p of pieces) for (const part of p.t.split(/(\n|[^\S\n\u00a0]+)/)) {
      if (!part) continue;
      if (/^\s+$/.test(part) && !/\u00a0/.test(part)) { atoms.push(part === "\n" ? "\n" : " ", []); continue; }
      const style = { ...base, ...p, b: base.b || p.b, i: p.i && base.font === "roboto", to: p.to };
      for (const bit of byFont(part, style, missing)) atoms.at(-1).push(bit);
    }
    const out = [], end = () => { out.push(line); line = { runs: [], w: 0 }; gap = 0; };
    let line = { runs: [], w: 0 }, gap = 0;
    const add = (r, w) => { line.runs.push({ ...r, x: line.w, w }); line.w += w; };
    for (const a of atoms) {
      if (a === "\n") { end(); continue; }
      if (a === " ") { gap = 1; continue; }
      if (!a.length) continue;
      let w = a.reduce((n, r) => n + width(r.t, r), 0), space = gap && line.runs.length ? width(" ", a[0]) : 0;
      if (line.runs.length && line.w + space + w > W) { end(); space = 0; }
      line.w += space; gap = 0;
      for (const r of a) {
        if (w <= W) { add(r, width(r.t, r)); continue; }
        let t = "";
        for (const ch of r.t) { if (t && line.w + width(t + ch, r) > W) { add({ ...r, t }, width(t, r)); end(); t = ""; } t += ch; }
        if (t) add({ ...r, t }, width(t, r));
      }
    }
    if (line.runs.length || !out.length) out.push(line);
    return out;
  }
  function byFont(t, r, missing) {
    const out = [];
    for (const ch of t) {
      const c = ch.codePointAt(0), font = glyphs[r.font].has(c) ? r.font : "roboto";
      if (!glyphs[font].has(c) && c !== 0xa0) missing.add(ch);
      if (out.at(-1)?.font === font) out.at(-1).t += ch; else out.push({ ...r, font, t: ch });
    }
    return out;
  }

  Layout.compose = (b, assets) => {
    const l = Layout.of(b), C = Layout.colors(b, l), page = size(l), gap = l.gap * MM, notes = [], missing = new Set(), inks = {};
    const X = l.left * MM, Y = l.top * MM, W = page.w - X - l.right * MM, H = page.h - Y - l.bottom * MM, col = (W - gap * (l.columns - 1)) / l.columns;
    const ink = name => inks[name] ||= Releases.ink(name), number = t => t.toLocaleString(T.locale, { maximumFractionDigits: 1 });
    const rich = (t, on) => Markdown.pieces(t).map(p => { const web = p.to && !p.to.startsWith("#"); return { t: p.t, b: p.b, i: p.i, u: p.u || web, s: p.s, to: web ? p.to : "", ...(p.c && !on && { color: ink("ink-" + p.c) }), ...(p.g && !on && { back: ink("wash-" + p.g), color: ink(p.c ? "ink-" + p.c : "text") }) }; });

    // Einen Baustein in seiner Breite setzen: { h, items } mit Orten ab der linken oberen Ecke, null = nichts zu zeigen
    function make(x, w) {
      const on = x.tone === "accent" ? Layout.onAccent(C) : "", pad = x.tone === "accent" || x.tone === "tint" ? 4 * MM : x.tone === "line" ? 2.5 * MM : 0, side = x.tone === "line" ? 0 : pad;
      const k = x.scale / 100, inner = w - 2 * side, items = [], text = on || C.text, accent = on || C.accent, body = l.body_size * k, t = x.source && topic(b, x.source);
      let y = 0;
      const base = { font: l.text_font, size: body, color: text }, head = { font: l.heading_font, size: l.heading_size * k, color: accent, b: 1 };
      const write = (pieces, style = base, { left = 0, max = inner, at = null, after = body * .55, align = x.align } = {}) => {
        const [asc, desc] = metrics[style.font], step = style.size * (style.size > l.body_size * 1.6 ? Math.min(l.line, 1.2) : l.line);
        let top = at ?? y;
        for (const line of lines(pieces, max, style, missing)) {
          const from = left + (align === "center" ? (max - line.w) / 2 : 0), y0 = top + (step - (asc + desc) * style.size) / 2 + asc * style.size;
          for (const r of line.runs) items.push({ kind: "text", ...r, x: from + r.x, y: y0 });
          top += step;
        }
        if (at === null) y = top + after;
        return top;
      };
      const image = (p, { max = inner, tall = H * .45, natural = .75, center = x.align === "center" } = {}, alt = "") => {
        const f = Math.min(max / p.w, tall / p.h, natural * k), iw = p.w * f, ih = p.h * f;
        items.push({ kind: "image", url: p.url, x: center ? (inner - iw) / 2 : 0, y, w: iw, h: ih, alt }); y += ih + body * .6;
      };
      const figure = source => {
        const p = assets.drawn.get(source), { title } = Diagrams.parse(source);
        if (!p?.url) { notes.push({ id: x.id, text: T("Ein Bild oder Diagramm fehlt oder lässt sich nicht zeichnen.") }); return; }
        if (!Diagrams.parse(source).title && !Diagrams.parse(source).descr) notes.push({ id: x.id, text: T("Dem Bild fehlt eine Beschreibung für Menschen, die es nicht sehen.") });
        if (on || x.tone) items.push({ kind: "rect", x: 0, y, w: 0, h: 0, color: C.paper });
        image({ ...p, w: p.w, h: p.h }, {}, Diagrams.alt(source));
        const rect = items.at(-2); if (rect?.kind === "rect" && !rect.w) Object.assign(rect, { x: items.at(-1).x, w: items.at(-1).w, h: items.at(-1).h });
        if (title) write([{ t: title }], { ...base, size: body * .85 });
      };
      const list = (part, wide = inner, left = 0) => part.items.forEach((item, i) => {
        const mark = part.kind === "ol" ? `${part.start + i}.` : "•", indent = Math.max(body * 1.1, width(mark, base) + body * .4);
        write([{ t: mark }], { ...base, color: accent }, { left, max: indent, at: y, align: "" });
        write(rich(item, on), base, { left: left + indent, max: wide - indent, after: i < part.items.length - 1 ? body * .25 : body * .55, align: "" });
      });
      const grid = t => {
        const n = t.rows[0].length, share = t.widths.length ? t.widths.map(v => v / 100 * inner) : t.rows[0].map(() => inner / n), left = share.map((_, i) => share.slice(0, i).reduce((a, v) => a + v, 0));
        const small = { ...base, size: body * .92 }, tall = t.rows.map(() => 0), ends = [];
        if (t.caption) write([{ t: t.caption }], { ...base, size: body * .85 }, { after: body * .2 });
        const spots = t.rows.flatMap((r, i) => r.flatMap((c, j) => c ? [{ c, i, j, max: share.slice(j, j + (c.c || 1)).reduce((a, v) => a + v, 0) - 6 }] : []));
        const put = (s, at) => write(rich(s.c.t, on), { ...small, b: s.c.b || s.i < t.head }, { left: left[s.j] + 3, max: s.max, at, align: s.c.a === "c" ? "center" : "" });
        for (const pass of [1, 2]) for (const s of spots) if ((s.c.r > 1) === (pass === 2)) {   // erst einzelne Zeilen, dann was über mehrere geht
          const from = items.length, need = put(s, 0) + 5; items.length = from;
          const last = s.i + (s.c.r || 1) - 1, have = tall.slice(s.i, last + 1).reduce((a, v) => a + v, 0);
          if (need > have) tall[last] += need - have;
        }
        let top = y;
        tall.forEach((h, i) => { ends.push(top); top += h; });
        for (const s of spots) { if (s.c.f && !on) items.push({ kind: "rect", x: left[s.j], y: ends[s.i], w: s.max + 6, h: tall.slice(s.i, s.i + (s.c.r || 1)).reduce((a, v) => a + v, 0), color: ink("cell-" + s.c.f) }); put(s, ends[s.i] + 2.5); }
        ends.forEach((at, i) => { if (i) items.push({ kind: "rect", x: 0, y: at - .25, w: inner, h: i === t.head ? 1 : .5, color: accent }); });
        y = top + body * .7;
      };
      // Listen als Kacheln: Vorteile und Zahlen
      const tiles = (rows, big) => {
        const n = Math.max(1, Math.min(rows.length, 3, Math.floor(inner / (big ? 90 : 135)))), space = Math.min(gap || body, 5 * MM), wide = (inner - space * (n - 1)) / n;
        for (let i = 0; i < rows.length; i += n) {
          const top = y; let low = y;
          rows.slice(i, i + n).forEach((item, j) => {
            const [h, rest] = split(item), left = j * (wide + space); let at = top;
            if (h) at = write(rich(h, on).map(p => ({ ...p, color: undefined, back: undefined })).map(({ color, back, ...p }) => p), { ...head, size: big ? body * 2.3 : body * 1.12 }, { left, max: wide, at }) + body * .1;
            if (rest) at = write(rich(rest, on), base, { left, max: wide, at });
            low = Math.max(low, at);
          });
          y = low + body * .7;
        }
      };
      const facts = rows => rows.forEach((item, i) => {
        const [h, rest] = split(item), wide = inner * .38;
        if (i) { items.push({ kind: "rect", x: 0, y: y - body * .3, w: inner, h: .5, color: accent }); y += body * .05; }
        const at = y, a = h ? write([{ t: h }], { ...base, b: 1 }, { max: wide - 6, at, align: "" }) : at, z = write(rich(rest || "", on), base, { left: h ? wide : 0, max: inner - (h ? wide : 0), at, align: "" });
        y = Math.max(a, z) + body * .55;
      });
      const flow = (parts, style) => {
        for (const part of parts) {
          if (part.table) grid(part.table);
          else for (const m of Markdown.blocks(part.p)) {
            if (Diagrams.is(m)) figure(m.t);
            else if (m.items && x.kind === "benefits") tiles(m.items);
            else if (m.items && x.kind === "numbers") tiles(m.items, true);
            else if (m.items && x.kind === "facts") facts(m.items);
            else if (m.items) list(m);
            else if (m.kind === "h") write(rich(m.t, on), { ...base, b: 1 }, { after: body * .2 });
            else if (m.kind === "code") write([{ t: m.t }], { ...base, font: "roboto", size: body * .9 });
            else if (m.kind === "note") { write([{ t: T.d(Markdown.TONES[m.tone]) }], { ...base, b: 1 }, { after: 0 }); write(rich(m.t, on), base); }
            else write(rich(m.t, on), style);
          }
        }
      };
      const own = x.text.trim(), parts = t ? Tables.flow(t) : own && x.kind !== "qr" ? [{ p: own }] : [];
      const top = () => { if (x.heading && t) write([{ t: t.title }], head, { after: body * .35 }); };
      if (x.source && !t) notes.push({ id: x.id, text: T("Der Abschnitt zu diesem Baustein steht nicht mehr im Buch.") });
      if (x.kind === "title") {
        const m = Covers.of(b);
        write([{ t: title(b, l) }], { ...head, size: l.title_size * k }, { after: body * .3 });
        if (m.subtitle) write([{ t: m.subtitle }], { ...base, size: body * 1.4 });
      } else if (x.kind === "logo") {
        const p = assets.pics[x.id], { brand } = Covers.of(b);
        if (p) image(p, { max: Math.min(inner, 60 * MM * k), tall: 14 * MM * k, natural: 1 }, brand); else if (brand && x.image !== "none" && l.logo !== "none") write([{ t: brand }], { ...head, size: body * 1.3 });
      } else if (x.kind === "qr") {
        const q = assets.codes[own];
        if (!own) notes.push({ id: x.id, text: T("Dem QR-Code fehlt die Adresse.") });
        else if (!q) notes.push({ id: x.id, text: T("Die Adresse ist zu lang für einen QR-Code.") });
        else {
          const wide = Math.min(inner, 28 * MM * k), f = wide / (q.size + 8 * q.cell), left = (x.align === "center" ? (inner - wide) / 2 : 0), edge = 4 * q.cell * f;   // vier Felder heller Rand, sonst lesen ihn Kameras nicht
          items.push({ kind: "rect", x: left, y, w: wide, h: wide, color: ink("paper") }, { kind: "cells", x: left + edge, y: y + edge, color: ink("text"), rects: q.rects.map(r => [r.x * f, r.y * f, r.w * f, r.h * f]) });
          y += wide + body * .4;
          write([{ t: own.replace(/^(https?:\/\/|mailto:|tel:)/, "").replace(/\/$/, ""), to: /^(https?:|mailto:|tel:)/.test(own) ? own : "" }], { ...base, size: body * .9 });
        }
      } else if (x.kind === "picture") {
        if (x.image && x.image !== "none") {
          const p = assets.pics[x.id];
          if (p) image(p, {}, x.alt); else notes.push({ id: x.id, text: T("Ein Bild oder Diagramm fehlt oder lässt sich nicht zeichnen.") });
          if (!x.alt.trim()) notes.push({ id: x.id, text: T("Dem Bild fehlt eine Beschreibung für Menschen, die es nicht sehen.") });
        } else if (drawings(t).length || parts.length) { top(); flow(parts, base); }
      } else if (x.kind === "contact" && !parts.length) {
        const { org, contact } = (b.release ? b.cover : Covers.get(b.id)) || {};
        for (const v of [org, contact]) if (v?.trim()) write([{ t: v.trim(), ...(v === org && { b: 1 }) }], base, { after: body * .1 });
      } else if (parts.length) {
        top();
        if (x.kind === "quote") { const from = y; flow(parts, { ...base, font: l.heading_font, size: body * 1.35 }); items.push({ kind: "rect", x: 0, y: from, w: 2, h: y - from - body * .55, color: accent }); for (const i of items.slice(0, -1)) if (i.kind === "text" && i.y > from) i.x += body * .9 * (x.align !== "center"); }
        else flow(parts, x.kind === "claim" ? { ...base, font: l.heading_font, size: body * 1.65 } : base);
      }
      if (!items.length) return null;
      if (own && x.source === "" || t) { const open = (t ? t.text.join("\n") : own).match(/(?<![\p{L}\p{N}])Offen:/gu)?.length; if (open) notes.push({ id: x.id, text: T("Hier ist noch etwas offen.") }); }
      const last = Math.max(...items.map(i => i.kind === "text" ? i.y + metrics[i.font][1] * i.size : i.kind === "cells" ? i.y : i.y + i.h));
      return { h: Math.max(last + 2 * pad, x.height * MM), pad, side, items };
    }

    // Zeilen des Rasters
    const rows = [[]];
    for (const x of l.blocks) {
      if (x.hidden) continue;
      const n = Math.min(x.width, l.columns), made = make(x, n * col + (n - 1) * gap);
      if (!made) { notes.push({ id: x.id, empty: true }); continue; }
      if (rows.at(-1).reduce((s, r) => s + r.n, 0) + n > l.columns) rows.push([]);
      rows.at(-1).push({ x, n, ...made });
    }
    const pages = [], fresh = () => { pages.push({ items: [], blocks: [] }); y = Y; };
    let y = 0; fresh();
    for (const row of rows.filter(r => r.length)) {
      const h = Math.max(...row.map(r => r.h));
      if (y > Y && y + h > Y + H + .5) fresh();
      if (h > H + .5) for (const r of row) if (r.h > H + .5) notes.push({ id: r.x.id, bad: true, text: T("Dieser Baustein ist höher als eine Seite und ragt über den Rand.") });
      let at = 0;
      for (const { x, n, items, pad, side } of row) {
        const left = X + at * (col + gap), w = n * col + (n - 1) * gap, now = pages.at(-1); at += n;
        now.blocks.push({ id: x.id, x: left, y, w, h });
        if (x.tone === "tint" || x.tone === "accent") now.items.push({ kind: "rect", x: left, y, w, h, color: x.tone === "tint" ? C.tint : C.accent });
        if (x.tone === "line") now.items.push({ kind: "rect", x: left, y, w, h: 1.5, color: C.accent });
        for (const i of items) now.items.push({ ...i, x: i.x + left + side, y: i.y + y + pad });
      }
      y += h + gap;
    }
    // Kopf- und Fußzeile
    const say = t => t.replace(/\{titel\}/g, title(b, l)).replace(/\{version\}/g, b.release ? `Release ${b.release.n}` : T.d("Entwurf")).replace(/\{datum\}/g, T.day(b.release?.at || new Date().toISOString()));
    pages.forEach((p, i) => {
      const small = { font: l.text_font, size: 8, color: C.text }, [asc] = metrics[l.text_font];
      const put = (t, base, right) => { for (const r of right.runs) p.items.push({ kind: "text", ...r, x: r.x + right.from, y: base }); };
      for (const [t, mid] of [[say(l.header), Y / 2], [say(l.footer), page.h - l.bottom * MM / 2]]) {
        if (!t.trim()) continue;
        const found = lines([{ t }], W - (mid > Y ? 40 : 0), small, missing);
        if (found.length > 1 && !i) notes.push({ text: T("Kopf- oder Fußzeile ist zu lang für eine Zeile.") });
        found.forEach((line, k) => put(t, mid + asc * 4 + k * 10, { ...line, from: X }));
      }
      if (l.numbers) { const [line] = lines([{ t: `${i + 1} / ${pages.length}` }], 60, small, missing); put("", page.h - l.bottom * MM / 2 + asc * 4, { ...line, from: X + W - line.w }); }
    });
    // Lesbarkeit
    const low = (name, a, z) => { const v = Layout.contrast(a, z); if (v < 4.5) notes.push({ text: T("{a}: Kontrast nur {b} zu 1, nötig sind 4,5.", { a: name, b: number(Math.floor(v * 10) / 10) }) }); }, tones = new Set(l.blocks.filter(x => !x.hidden).map(x => x.tone));
    low(T("Text auf dem Hintergrund"), C.text, C.paper); low(T("Akzentfarbe auf dem Hintergrund"), C.accent, C.paper);
    if (tones.has("tint")) { low(T("Text auf der hellen Fläche"), C.text, C.tint); low(T("Akzentfarbe auf der hellen Fläche"), C.accent, C.tint); }
    if (tones.has("accent")) low(T("Text auf der Akzentfarbe"), Layout.onAccent(C), C.accent);
    if (assets.background) notes.push({ text: T("Ob der Text auf dem Hintergrundbild lesbar ist, bitte selbst prüfen.") });
    if (missing.size) notes.push({ text: T("Diese Zeichen gibt es in den Schriften nicht: {a}", { a: [...missing].slice(0, 12).join(" ") }) });
    if (pages.length > l.limit) notes.unshift({ bad: true, text: l.limit === 1 ? T("Der Inhalt braucht {n} Seiten, vorgesehen ist eine. Kürzen Sie Text, oder ändern Sie Größe, Abstände und Ränder.", { n: pages.length }) : T("Der Inhalt braucht {n} Seiten, vorgesehen sind höchstens {m}. Kürzen Sie Text, oder ändern Sie Größe, Abstände und Ränder.", { n: pages.length, m: l.limit }) });
    return { ...page, pages, notes, paper: C.paper, background: assets.background, title: title(b, l) };
  };

  // ---------- Zeichnen ----------
  const n = v => Math.round(v * 100) / 100;
  Layout.svg = (made, i, mark = "") => {
    const p = made.pages[i], item = x => x.kind === "rect" ? `<rect x="${n(x.x)}" y="${n(x.y)}" width="${n(x.w)}" height="${n(x.h)}" fill="${x.color}"/>`
      : x.kind === "cells" ? `<g fill="${x.color}" shape-rendering="crispEdges" transform="translate(${n(x.x)} ${n(x.y)})">${x.rects.map(r => `<rect x="${r[0]}" y="${r[1]}" width="${r[2]}" height="${r[3]}"/>`).join("")}</g>`
      : x.kind === "image" ? `<image href="${x.url}" x="${n(x.x)}" y="${n(x.y)}" width="${n(x.w)}" height="${n(x.h)}"/>`
      : `${x.back ? `<rect x="${n(x.x)}" y="${n(x.y - x.size)}" width="${n(x.w)}" height="${n(x.size * 1.25)}" fill="${x.back}"/>` : ""}<text x="${n(x.x)}" y="${n(x.y)}" font-family="${family(x.font)}" font-size="${n(x.size)}"${x.b ? ' font-weight="700"' : ""}${x.i ? ' font-style="italic"' : ""}${x.u || x.s ? ` text-decoration="${[x.u && "underline", x.s && "line-through"].filter(Boolean).join(" ")}"` : ""} fill="${x.color}">${esc(x.t)}</text>`;
    return `<svg viewBox="0 0 ${n(made.w)} ${n(made.h)}" role="img" aria-label="${esc(T("Seite {a} von {b}", { a: i + 1, b: made.pages.length }))}"><rect width="100%" height="100%" fill="${made.paper}"/>${made.background ? `<image href="${made.background.url}" width="100%" height="100%" preserveAspectRatio="none"/>` : ""}${p.items.map(item).join("")}${p.blocks.map(x => `<rect class="spot${x.id === mark ? " on" : ""}" data-block="${x.id}" x="${n(x.x)}" y="${n(x.y)}" width="${n(x.w)}" height="${n(x.h)}"/>`).join("")}</svg>`;
  };
  Layout.blob = (made, language = "de") => new Promise((ok, no) => {
    const at = (x, y) => ({ absolutePosition: { x, y } });
    const item = x => x.kind === "rect" ? { canvas: [{ type: "rect", x: 0, y: 0, w: x.w, h: x.h, color: x.color }], ...at(x.x, x.y) }
      : x.kind === "cells" ? { canvas: x.rects.map(r => ({ type: "rect", x: r[0], y: r[1], w: r[2], h: r[3], color: x.color })), ...at(x.x, x.y) }
      : x.kind === "image" ? { image: x.url, width: x.w, height: x.h, ...at(x.x, x.y) }
      : { text: x.t, font: x.font, fontSize: x.size, bold: !!x.b, italics: !!x.i, color: x.color, ...(x.back && { background: x.back }), ...((x.u || x.s) && { decoration: [x.u && "underline", x.s && "lineThrough"].filter(Boolean) }), ...(x.to && { link: x.to }), noWrap: true, ...at(x.x, x.y - metrics[x.font][0] * x.size) };
    const content = made.pages.flatMap((p, i) => [...(i ? [{ text: "", pageBreak: "before" }] : []), { canvas: [{ type: "rect", x: 0, y: 0, w: made.w, h: made.h, color: made.paper }], ...at(0, 0) },
      ...(made.background ? [{ image: made.background.url, width: made.w, height: made.h, ...at(0, 0) }] : []), ...p.items.map(item)]);
    const four = f => ({ normal: f[0], bold: f[1], italics: f[2] || f[0], bolditalics: f[3] || f[1] });
    try { pdfMake.createPdf({ info: { title: made.title, creator: MARKE.name }, language, pageSize: { width: made.w, height: made.h }, pageMargins: [0, 0, 0, 0], defaultStyle: { font: "roboto", lineHeight: 1, fontSize: 1 }, content }, undefined, Object.fromEntries(Object.entries(FILES).map(([k, f]) => [k, four(f)])), files).getBlob(ok); } catch (e) { no(e); }
  });
  // Seiten eines Buchs oder Releases, in seiner Sprache. Die Hinweise dazu stehen in der Sprache der Oberfläche
  Layout.make = async b => { const code = b.language || "de", assets = await Layout.prepare(b); return T.inBook(code, () => Layout.compose(b, assets)); };
  Layout.pdf = async b => { const made = await Layout.make(b); return { blob: await Layout.blob(made, b.language || "de"), made }; };
}

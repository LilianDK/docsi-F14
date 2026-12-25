/* Tabellen: Aufbau, Umbau, Anzeige, Excel und LaTeX. Hier ohne Bedienung, der Editor steht in table-editor.js.
   Eine Tabelle ist { caption, head, widths, wide, rows }:
     head    Zahl der Kopfzeilen, sie stehen in rows ganz oben
     widths  Spaltenbreiten in Prozent, leer = automatisch
     auto    1 = von docsi gefüllt (js/sbom.js), nicht von Hand änderbar
     wide    true = im PDF auf eigener Seite im Querformat
     rows    je Zelle { t: Text, c/r: verbundene Spalten/Zeilen, a: "c"|"r" Ausrichtung, b: fett, m: Code, f: Farbe 1–5 }
             oder null, wenn eine verbundene Zelle den Platz einnimmt
   Alle Umbau-Funktionen geben eine neue Tabelle zurück und lassen die alte unverändert. */
const Tables = {
  LONG: 40,   // ab so vielen Zeilen bekommt eine Tabelle eine Suche und scrollt in sich
  cell: (t = "") => ({ t }),
  empty: (rows = 3, cols = 3) => ({ caption: "", head: 1, widths: [], wide: false, rows: Array.from({ length: rows }, () => Array.from({ length: cols }, () => Tables.cell())) }),
  // Bringt jede Eingabe in Form: altes Format { caption, cols, rows }, fehlende Zellen, kaputte Verbindungen
  norm(t) {
    const old = Array.isArray(t.cols), src = old ? [t.cols, ...t.rows.map(r => r.map((v, j) => j < t.mono ? { t: v, m: 1 } : v))] : t.rows || [];
    const g = [], taken = (i, j) => g[i]?.[j] !== undefined;
    src.forEach((row, i) => {
      g[i] ||= [];
      row.forEach((v, j) => {
        if (taken(i, j)) return;
        const x = v && typeof v === "object" ? v : { t: v ?? "" }, c = { t: String(x.t ?? "") };
        let cs = Math.max(1, Math.min(x.c | 0 || 1, 60)), rs = Math.max(1, Math.min(x.r | 0 || 1, src.length - i));
        for (let k = 1; k < cs; k++) if (taken(i, j + k)) cs = k;
        if (cs > 1) c.c = cs; if (rs > 1) c.r = rs;
        if (x.a === "c" || x.a === "r") c.a = x.a;
        if (x.b) c.b = 1; if (x.m) c.m = 1; if (x.f >= 1 && x.f <= 5) c.f = x.f | 0;
        for (let a = 0; a < rs; a++) for (let b = 0; b < cs; b++) (g[i + a] ||= [])[j + b] = null;
        g[i][j] = c;
      });
    });
    const n = Math.max(1, ...g.map(r => r.length));
    for (const r of g) for (let j = 0; j < n; j++) if (r[j] === undefined) r[j] = this.cell();
    // null ohne Zelle, die ihn abdeckt, wird wieder eine leere Zelle
    const cover = g.map(r => r.map(() => false));
    g.forEach((r, i) => r.forEach((c, j) => { if (c) for (let a = 0; a < (c.r || 1); a++) for (let b = 0; b < (c.c || 1); b++) cover[i + a][j + b] = true; }));
    g.forEach((r, i) => r.forEach((c, j) => { if (!c && !cover[i][j]) r[j] = this.cell(); }));
    const w = Array.isArray(t.widths) && t.widths.length === n && t.widths.every(x => x > 0) ? t.widths.map(Number) : [];
    const out = { caption: String(t.caption || ""), head: old ? 1 : Math.max(0, t.head | 0), widths: w, wide: !!t.wide, ...(t.auto && { auto: 1 }), rows: g.length ? g : [[this.cell()]] };
    out.head = this.border(out.rows, Math.min(out.head, out.rows.length));
    return out;
  },
  // Kopf und Inhalt dürfen sich keine verbundene Zelle teilen: Grenze nach unten schieben, bis es passt
  border(rows, n) {
    for (let i = 0; i < n; i++) for (const c of rows[i]) if (c) n = Math.max(n, i + (c.r || 1));
    return Math.min(n, rows.length);
  },
  origin(rows, i, j) {
    for (let a = i; a >= 0; a--) for (let b = j; b >= 0; b--) { const c = rows[a][b]; if (c && a + (c.r || 1) > i && b + (c.c || 1) > j) return [a, b]; }
    return [i, j];
  },
  // Rechteck so weit aufziehen, dass keine verbundene Zelle angeschnitten wird: [oben, links, unten, rechts]
  span(rows, [i1, j1, i2, j2]) {
    let q = [Math.min(i1, i2), Math.min(j1, j2), Math.max(i1, i2), Math.max(j1, j2)];
    for (;;) {
      const n = [...q];
      for (let i = q[0]; i <= q[2]; i++) for (let j = q[1]; j <= q[3]; j++) {
        const [a, b] = this.origin(rows, i, j), c = rows[a][b];
        n[0] = Math.min(n[0], a); n[1] = Math.min(n[1], b); n[2] = Math.max(n[2], a + (c.r || 1) - 1); n[3] = Math.max(n[3], b + (c.c || 1) - 1);
      }
      if (n.every((v, k) => v === q[k])) return q;
      q = n;
    }
  },
  copy: t => JSON.parse(JSON.stringify(t)),
  each(t, [i1, j1, i2, j2], f) { for (let i = i1; i <= i2; i++) for (let j = j1; j <= j2; j++) if (t.rows[i][j]) f(t.rows[i][j]); },
  set(t, box, change) { t = this.copy(t); this.each(t, this.span(t.rows, box), c => { for (const k in change) if (change[k]) c[k] = change[k]; else delete c[k]; }); return t; },
  merge(t, box) {
    t = this.copy(t);
    const [i1, j1, i2, j2] = this.span(t.rows, box), text = [];
    if (i1 < t.head && i2 >= t.head) return null;
    this.each(t, [i1, j1, i2, j2], c => { if (c.t.trim()) text.push(c.t); });
    const first = t.rows[i1][j1];
    for (let i = i1; i <= i2; i++) for (let j = j1; j <= j2; j++) t.rows[i][j] = null;
    const c = t.rows[i1][j1] = { ...first, t: text.join("\n") };
    delete c.c; delete c.r;
    if (j2 > j1) c.c = j2 - j1 + 1; if (i2 > i1) c.r = i2 - i1 + 1;
    return t;
  },
  split(t, box) {
    t = this.copy(t);
    const [i1, j1, i2, j2] = this.span(t.rows, box);
    for (let i = i1; i <= i2; i++) for (let j = j1; j <= j2; j++) {
      const c = t.rows[i][j];
      if (!c) { t.rows[i][j] = this.cell(); continue; }
      const { c: cs = 1, r: rs = 1 } = c; delete c.c; delete c.r;
      const style = { ...c, t: "" };
      for (let a = 0; a < rs; a++) for (let b = 0; b < cs; b++) if (a || b) t.rows[i + a][j + b] = { ...style };
    }
    return t;
  },
  flip: rows => rows[0].map((_, j) => rows.map(r => { const c = r[j]; if (!c) return null; const { c: cs, r: rs, ...x } = c; return { ...x, ...(rs && { c: rs }), ...(cs && { r: cs }) }; })),
  rowIn(rows, at) {
    const like = rows[Math.min(at, rows.length - 1)];
    const row = like.map((_, j) => {
      if (!at || at >= rows.length || rows[at][j]) return this.cell();
      const [a, b] = this.origin(rows, at, j);
      if (a === at) return this.cell();
      if (b === j) rows[a][b].r++;
      return null;
    });
    rows.splice(at, 0, row);
  },
  rowOut(rows, at) {
    rows[at].forEach((c, j) => {
      if (c?.r > 1) { const { r, ...x } = c; rows[at + 1][j] = { ...x, ...(r > 2 && { r: r - 1 }) }; }
      else if (!c) { const [a, b] = this.origin(rows, at, j); if (a < at && b === j && --rows[a][b].r < 2) delete rows[a][b].r; }
    });
    rows.splice(at, 1);
  },
  addRow(t, at) { t = this.copy(t); this.rowIn(t.rows, at); if (at < t.head) t.head++; return t; },
  addCol(t, at) {
    t = this.copy(t); const g = this.flip(t.rows); this.rowIn(g, at); t.rows = this.flip(g);
    if (t.widths.length) { t.widths.splice(at, 0, 100 / t.widths.length); t.widths = this.share(t.widths); }
    return t;
  },
  dropRows(t, from, to) {
    if (to - from + 1 >= t.rows.length) return null;
    t = this.copy(t);
    for (let i = to; i >= from; i--) { this.rowOut(t.rows, i); if (i < t.head) t.head--; }
    return t;
  },
  dropCols(t, from, to) {
    if (to - from + 1 >= t.rows[0].length) return null;
    t = this.copy(t); const g = this.flip(t.rows);
    for (let j = to; j >= from; j--) this.rowOut(g, j);
    t.rows = this.flip(g);
    if (t.widths.length) { t.widths.splice(from, to - from + 1); t.widths = this.share(t.widths); }
    return t;
  },
  // Breiten auf zusammen 100 bringen
  share(w) { const s = w.reduce((a, b) => a + b, 0); return w.map(x => Math.round(x / s * 1000) / 10); },
  // Fremde Tabelle ab einer Zelle einsetzen und dabei bei Bedarf vergrößern
  insert(t, part, i, j) {
    t = this.copy(t);
    while (t.rows.length < i + part.rows.length) this.rowIn(t.rows, t.rows.length);
    const n = j + part.rows[0].length;
    if (t.rows[0].length < n) { t.rows.forEach(r => { while (r.length < n) r.push(this.cell()); }); t.widths = []; }
    t = this.split(t, [i, j, i + part.rows.length - 1, n - 1]);
    part.rows.forEach((r, a) => r.forEach((c, b) => { t.rows[i + a][j + b] = c && { ...c }; }));
    t.head = this.border(t.rows, t.head);
    return t;
  },

  // Reiner Text, Zeile für Zeile: für Suche, Chat und Vergleich
  lines: t => [t.caption, ...t.rows.map(r => r.filter(Boolean).map(c => c.t).join(" | "))].filter(x => x.trim()),
  // Nur ein Platzhalter für eine Tabelle, kein Text zum Lesen
  spot: p => /^\s*\[Tabelle \d+\]\s*$/i.test(p),
  of: t => t.tables || (t.table ? [Tables.norm(t.table)] : []),
  // Text und Tabellen in Lesereihenfolge. Der Absatz [Tabelle 2] setzt die zweite Tabelle an diese Stelle, alle übrigen folgen am Ende
  flow(t) {
    const all = this.of(t), used = new Set(), out = [];
    for (const p of t.text) {
      const n = /^\s*\[Tabelle (\d+)\]\s*$/i.exec(p)?.[1] - 1;
      if (all[n] && !used.has(n)) { used.add(n); out.push({ table: all[n], n }); } else out.push({ p });
    }
    all.forEach((table, n) => { if (!used.has(n)) out.push({ table, n }); });
    return out;
  },

  // Nummer im ganzen Buch, in Lesereihenfolge. n ist die Stelle der Tabelle in ihrem Abschnitt. 0 = steht (noch) nicht im Buch
  orders: new WeakMap(),
  number(b, topic, n) {
    if (!b?.chapters) return 0;
    let order = this.orders.get(b.chapters);
    if (!order) {
      order = new Map(); let k = 0;
      for (const t of b.chapters.flatMap(c => [c, ...(c.sections || [])])) for (const x of this.flow(t)) if (x.table) order.set(`${t.id}/${x.n}`, ++k);
      this.orders.set(b.chapters, order);
    }
    return order.get(`${topic}/${n}`) || 0;
  },
  label: (t, nr) => nr ? `${T.d("Tabelle")} ${nr}${t.caption ? `: ${t.caption}` : ""}` : t.caption,

  // text(Zelle) liefert fertiges HTML, title steht über der Tabelle
  html(t, esc, text, title = t.caption) {
    const n = t.rows[0].length, plain = t.head === 1 && t.rows.every(r => r.every(c => c && !c.c && !c.r));
    const row = (r, i) => `<tr>${r.map((c, j) => {
      if (!c) return "";
      const tag = i < t.head ? "th" : "td", cls = [c.a && "a-" + c.a, c.b && "b", c.m && "m", c.f && "f-" + c.f].filter(Boolean).join(" ");
      return `<${tag}${i < t.head ? ` scope="${c.c ? "colgroup" : "col"}"` : ""}${c.c ? ` colspan="${c.c}"` : ""}${c.r ? ` rowspan="${c.r}"` : ""}${cls && ` class="${cls}"`}${plain && i ? ` data-l="${esc(t.rows[0][j].t)}"` : ""}>${text(c.t)}</${tag}>`;
    }).join("")}</tr>`;
    const many = t.rows.length - t.head > this.LONG;
    return `${many ? TableSearch.html(esc(title || T("Tabelle"))) : ""}<div class="scroll${many ? " long" : ""}" role="region" tabindex="0" aria-label="${esc(title || T("Tabelle"))}"><table class="${plain ? "plain" : ""}${n > 4 ? " many" : ""}">
      ${title ? `<caption>${esc(title)}</caption>` : ""}${t.widths.length ? `<colgroup>${t.widths.map(w => `<col width="${w}%">`).join("")}</colgroup>` : ""}
      ${t.head ? `<thead>${t.rows.slice(0, t.head).map(row).join("")}</thead>` : ""}<tbody>${t.rows.slice(t.head).map((r, i) => row(r, i + t.head)).join("")}</tbody></table></div>`;
  },

  // Zwischenablage aus Excel, Word oder einer Webseite; null, wenn keine Tabelle darin steckt
  paste(html, text) {
    const el = html && new DOMParser().parseFromString(html, "text/html").querySelector("table");
    if (el) {
      const num = (c, k) => Math.max(1, Math.min(c.getAttribute(k) | 0 || 1, 200)), g = [];
      const trs = [...el.rows].slice(0, 2000);
      trs.forEach((tr, i) => {
        g[i] ||= []; let j = 0;
        for (const td of tr.cells) {
          while (g[i][j] !== undefined) j++;
          for (const br of td.querySelectorAll("br")) br.replaceWith("\u2028");
          const st = td.style, c = { t: td.textContent.replace(/\s*\u2028\s*/g, "\u2028").replace(/[^\S\u2028]+/g, " ").replace(/\u2028/g, "\n").trim(), c: num(td, "colspan"), r: Math.min(num(td, "rowspan"), trs.length - i) };
          const a = st.textAlign || td.getAttribute("align");
          if (a === "center") c.a = "c"; if (a === "right") c.a = "r";
          if (parseInt(st.fontWeight) >= 600 || st.fontWeight === "bold" || td.querySelector(":scope > b, :scope > strong") || td.tagName === "TH") c.b = 1;
          for (let a = 0; a < c.r; a++) for (let b = 0; b < c.c; b++) (g[i + a] ||= [])[j + b] = null;
          g[i][j] = c; j += c.c;
        }
      });
      return g.length ? this.norm({ rows: g.map(r => Array.from(r, c => c === undefined ? this.cell() : c)) }) : null;
    }
    if (/\\begin\{(tabular|longtable|tabularx|tabular\*)\}/.test(text)) return this.fromLatex(text).table;
    if (!/\t/.test(text)) return null;
    const rows = [[""]]; let quoted = false;
    const s = text.replace(/\r\n?/g, "\n").replace(/\n$/, "");
    for (let k = 0; k < s.length; k++) {
      const row = rows.at(-1), ch = s[k];
      if (quoted) { if (ch === '"' && s[k + 1] === '"') { row[row.length - 1] += '"'; k++; } else if (ch === '"') quoted = false; else row[row.length - 1] += ch; }
      else if (ch === '"' && row.at(-1) === "") quoted = true;
      else if (ch === "\t") row.push(""); else if (ch === "\n") rows.push([""]); else row[row.length - 1] += ch;
    }
    return this.norm({ rows });
  }
};

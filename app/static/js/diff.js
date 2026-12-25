/* Vergleich zweier Stände eines Buchs, wie bei einem Pull Request: Entferntes rot mit −, Neues grün mit +, einzelne Wörter markiert,
   Unverändertes eingeklappt. Benutzt vor dem Einfrieren (review.js) und im Änderungsdokument der Releases (releases.js). */
const Diff = {
  split: (() => { try { return localStorage.getItem("docsi-diff") === "split"; } catch { return false; } })(),   // nebeneinander statt untereinander

  // Kürzeste Folge aus gleich, weg, neu (längste gemeinsame Teilfolge)
  seq(a, b) {
    let s = 0, e = 0;
    while (s < a.length && s < b.length && a[s] === b[s]) s++;
    while (e < a.length - s && e < b.length - s && a.at(-1 - e) === b.at(-1 - e)) e++;
    const x = a.slice(s, a.length - e), y = b.slice(s, b.length - e), same = t => ({ op: "", t }), out = a.slice(0, s).map(same);
    if (x.length * y.length > 4e6) out.push(...x.map(t => ({ op: "del", t })), ...y.map(t => ({ op: "ins", t })));   // zu groß: ganz alt, dann ganz neu
    else {
      const w = y.length + 1, L = new Uint32Array((x.length + 1) * w);
      for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--) L[i * w + j] = x[i] === y[j] ? L[(i + 1) * w + j + 1] + 1 : Math.max(L[(i + 1) * w + j], L[i * w + j + 1]);
      let i = 0, j = 0;
      while (i < x.length || j < y.length) {
        if (i < x.length && j < y.length && x[i] === y[j]) { out.push(same(x[i])); i++; j++; }
        else if (i < x.length && (j === y.length || L[(i + 1) * w + j] >= L[i * w + j + 1])) out.push({ op: "del", t: x[i++] });
        else out.push({ op: "ins", t: y[j++] });
      }
    }
    return [...out, ...a.slice(a.length - e).map(same)];
  },
  // Zwei Zeilen Wort für Wort als Stücke { op, t }; null, wenn sie kaum etwas gemeinsam haben
  words(a, b) {
    const cut = t => t.match(/\[[^[\]\n]+\]\([^\s()]+\)|\s+|[\p{L}\p{N}_]+|[^\s\p{L}\p{N}_]/gu) || [], out = [];
    const d = this.seq(cut(a), cut(b)), size = f => d.filter(f).reduce((n, s) => n + s.t.trim().length, 0);
    const both = size(s => !s.op), sizes = [size(s => s.op !== "ins"), size(s => s.op !== "del")];
    if (both < Math.min(...sizes) * .4 || both < Math.max(...sizes) * .2) return null;
    // Nur ein Leerzeichen zwischen zwei Änderungen: zusammenziehen, sonst wechselt es Wort für Wort
    let del = "", ins = "";
    const flush = () => { if (del) out.push({ op: "del", t: del }); if (ins) out.push({ op: "ins", t: ins }); del = ins = ""; };
    d.forEach((s, i) => {
      if (s.op === "del") del += s.t; else if (s.op === "ins") ins += s.t;
      else if (!s.t.trim() && del && ins && d[i + 1]?.op) { del += s.t; ins += s.t; }
      else { flush(); if (out.length && !out.at(-1).op) out.at(-1).t += s.t; else out.push({ op: "", t: s.t }); }
    });
    flush();
    return out;
  },
  // Zeilen einander zuordnen: { op: "" | "del" | "ins" | "mix", a, b, i, j }. like(i, j) sagt, ob zwei verschiedene Zeilen zusammengehören
  pair(a, b, like) {
    const out = []; let i = 0, j = 0, del = [], ins = [];
    const flush = () => {
      let from = 0;
      for (const d of del) {
        const k = ins.findIndex((n, k) => k >= from && like(d, n));
        if (k < 0) { out.push({ op: "del", i: d }); continue; }
        for (; from < k; from++) out.push({ op: "ins", j: ins[from] });
        out.push({ op: a[d] === b[ins[k]] ? "" : "mix", i: d, j: ins[k] }); from = k + 1;
      }
      for (; from < ins.length; from++) out.push({ op: "ins", j: ins[from] });
      del = []; ins = [];
    };
    for (const s of this.seq(a, b)) if (s.op === "del") del.push(i++); else if (s.op === "ins") ins.push(j++); else { flush(); out.push({ op: "", i: i++, j: j++ }); }
    flush();
    return out;
  },
  flat: b => b.chapters.flatMap((c, i) => [c, ...(c.sections || [])].map((t, j) => ({ ...t, nr: j ? `${i + 1}.${j}` : `${i + 1}` })))
};
{
  const { esc } = Docs, SIGN = { "": "", del: "−", ins: "+", mix: "±" }, NAME = { del: T("Entfernt"), ins: T("Neu"), mix: T("Geändert") };
  const sign = op => `<span class="dsign"${op ? ` role="img" aria-label="${NAME[op]}"` : ' aria-hidden="true"'}>${SIGN[op]}</span>`;
  // Links lesbar, mit Nummer und Titel aus dem jeweiligen Stand
  const say = (t, b) => esc(Links.plain(t, b, g => !g ? T("Link defekt") : `${T("Link zu")} ${g.web ? g.href : `${g.nr} ${g.title}`}`));
  const side = (pieces, op, b) => pieces.filter(s => !s.op || s.op === op).map(s => s.op ? `<${op}>${say(s.t, b)}</${op}>` : say(s.t, b)).join("");
  const lined = t => [...t.text.filter(p => !Tables.spot(p)).flatMap(p => Markdown.bare(p).split("\n")).filter(l => l.trim()), ...(t.steps || [])];

  // Unverändertes bis auf eine Zeile Umgebung einklappen. rows = [{ op }], draw(Zeilen) liefert HTML
  const fold = (rows, draw, what) => {
    const near = rows.map((r, i) => r.op || r.keep || rows[i - 1]?.op || rows[i + 1]?.op), out = [];
    for (let i = 0; i < rows.length;) {
      let e = i; while (e < rows.length && !!near[e] === !!near[i]) e++;
      const part = rows.slice(i, e);
      out.push(near[i] || part.length < 2 ? { html: draw(part) } : { html: draw(part), n: part.length });
      i = e;
    }
    return out.map(x => x.n ? what(x.n, x.html) : x.html).join("");
  };
  const text = (o, t, before, now) => {
    const a = o ? lined(o) : [], b = t ? lined(t) : [], mixed = new Map();
    const rows = Diff.pair(a, b, (i, j) => { const w = Diff.words(a[i], b[j]); if (w) mixed.set(`${i}/${j}`, w); return !!w; });
    if (!rows.some(r => r.op)) return o && t && o.text.join("\n\n") !== t.text.join("\n\n") ? `<p class="was">${T("Nur die Formatierung wurde geändert.")}</p>` : "";
    const cell = (op, html) => `<div class="dline${op ? " " + op : ""}">${sign(op)}<div class="text"${T.doc}>${html}</div></div>`, none = '<div class="dline none"></div>';
    const draw = list => list.map(r => {
      const w = mixed.get(`${r.i}/${r.j}`), left = r.i === undefined ? null : r.op === "mix" ? side(w, "del", before) : say(a[r.i], before), right = r.j === undefined ? null : r.op === "mix" ? side(w, "ins", now) : say(b[r.j], now);
      if (!Diff.split) return r.op === "" ? cell("", right) : (left === null ? "" : cell("del", left)) + (right === null ? "" : cell("ins", right));
      return (left === null ? none : cell(r.op && "del", left)) + (right === null ? none : cell(r.op && "ins", right));
    }).join("");
    return `<div class="dtext${Diff.split ? " split" : ""}">${fold(rows, draw, (n, html) => `<details><summary>${T("{a} Zeilen unverändert", { a: n })}</summary><div class="${Diff.split ? "split" : ""}">${html}</div></details>`)}</div>`;
  };

  // Tabellen Zelle für Zelle. Zeilen und Spalten werden über ihren Inhalt zugeordnet
  const grid = t => t.rows.map(r => r.map(c => c ? c.t : ""));
  const table = (o, t, before, now) => {
    if (JSON.stringify(o) === JSON.stringify(t)) return "";
    const A = o ? grid(o) : [], B = t ? grid(t) : [], head = (t || o).head, name = (t || o).caption;
    if (o && t && o.caption === t.caption && JSON.stringify(A) === JSON.stringify(B)) return `<p class="was">${name ? T("Tabelle „{a}“", { a: esc(name) }) : T("Tabelle")}${T(": Nur die Gestaltung wurde geändert.")}</p>`;
    const key = (g, n) => g[0]?.map((_, j) => JSON.stringify(g.slice(0, Math.max(1, n)).map(r => r[j]))) || [];
    const share = (x, y) => { const s = x.filter((v, k) => v === y[k] && v.trim()).length; return s / Math.max(1, Math.min(x.filter(v => v.trim()).length, y.filter(v => v.trim()).length)); };
    const col = (g, j) => g.map(r => r[j]);
    // Spalten: gleicher Kopf, sonst ähnlicher Inhalt. Bei gleicher Anzahl gilt im Zweifel die Position
    const cols = !A.length ? B[0].map((_, j) => ({ op: "ins", j })) : !B.length ? A[0].map((_, i) => ({ op: "del", i }))
      : Diff.pair(key(A, o.head), key(B, t.head), (i, j) => (A[0].length === B[0].length && i === j) || share(col(A, i), col(B, j)) > .5);
    const both = cols.filter(c => c.i !== undefined && c.j !== undefined), ra = A.map(r => both.map(c => r[c.i])), rb = B.map(r => both.map(c => r[c.j]));
    const rows = Diff.pair(ra.map(r => JSON.stringify(r)), rb.map(r => JSON.stringify(r)), (i, j) => o?.auto && t?.auto ? ra[i][0] === rb[j][0] : share(ra[i], rb[j]) >= .3 || (i === 0 && j === 0 && head > 0) || !!Diff.words(ra[i].join(" "), rb[j].join(" ")));
    const shift = cols.some(c => c.op === "ins" || c.op === "del");
    rows.forEach(r => { r.keep = (r.j ?? r.i) < head; });
    const inner = (r, c) => {
      const x = r.i === undefined || c.i === undefined ? null : A[r.i][c.i], y = r.j === undefined || c.j === undefined ? null : B[r.j][c.j];
      if (x === null && y === null) return ["", ""];
      if (x === null) return ["ins", y && `<ins>${say(y, now)}</ins>`];
      if (y === null) return ["del", x && `<del>${say(x, before)}</del>`];
      if (x === y) return ["", say(y, now)];
      const w = Diff.words(x, y) || [{ op: "del", t: x }, { op: "ins", t: y }];
      return ["mix", w.map(s => s.op ? `<${s.op}>${say(s.t, s.op === "del" ? before : now)}</${s.op}>` : say(s.t, now)).join(" ")];
    };
    const draw = list => list.map(r => { const tag = r.keep ? "th" : "td"; return `<tr class="${r.op === "mix" ? "" : r.op}"><td class="dsign">${sign(r.op)}</td>${cols.map(c => { const [op, html] = inner(r, c); return `<${tag}${op ? ` class="${op}"` : ""}>${html}</${tag}>`; }).join("")}</tr>`; }).join("");
    const caption = !o || !t || o.caption === t.caption ? esc(name) : `${o.caption ? `<del>${esc(o.caption)}</del> ` : ""}${t.caption ? `<ins>${esc(t.caption)}</ins>` : ""}`;
    const body = fold(rows, draw, (n, html) => `</tbody><tbody><tr class="dmore"><td colspan="${cols.length + 1}"><button type="button" class="link" data-more>${T("{a} Zeilen unverändert", { a: n })}</button></td></tr></tbody><tbody hidden>${html}</tbody><tbody>`);
    return `<div class="scroll" role="region" tabindex="0" aria-label="${T("Vergleich der Tabelle {a}", { a: esc(name) })}"><table class="dtable"><caption>${!o ? T("Neue Tabelle.") + " " : !t ? T("Tabelle entfernt.") + " " : ""}${shift && o && t ? T("Spalten geändert.") + " " : ""}${caption}</caption><tbody>${body}</tbody></table></div>`;
  };
  const tables = (o, t, before, now) => {
    const a = o ? Tables.of(o) : [], left = a.map((_, i) => i), out = [];
    const take = f => { const k = left.findIndex(f); return k < 0 ? null : a[left.splice(k, 1)[0]]; };
    const b = t ? Tables.of(t) : [], found = b.map(x => take(i => JSON.stringify(a[i]) === JSON.stringify(x)));
    b.forEach((x, j) => { found[j] ||= x.caption ? take(i => a[i].caption === x.caption) : null; });
    b.forEach((x, j) => { found[j] ||= take(i => i === j) || (a.length === b.length ? take(() => true) : null); out.push(table(found[j], x, before, now)); });
    return [...out, ...left.map(i => table(a[i], null, before, now))].join("");
  };

  const FIELDS = { title: T("Titel"), subtitle: T("Untertitel"), text: T("Text"), org: T("Organisation"), contact: T("Ansprechpartner"), level: T("Vertraulichkeit") };
  // Überschrift, Texte und Tabellen eines Abschnitts. c ist der Eintrag aus der Liste der Änderungen
  Diff.topic = (c, before, now) => {
    const get = b => Diff.flat(b).find(t => t.id === c.id), o = get(before), t = get(now);
    return text(o, t, before, now) + tables(o, t, before, now);
  };
  Diff.title = c => c.was && c.nr && c.was.title !== c.title ? `<del>${esc(c.was.title)}</del> <ins>${esc(c.title)}</ins>` : esc(c.title ?? c.was.title);
  Diff.moved = c => c.was && c.nr && c.was.nr !== c.nr ? T("Vorher {a}.", { a: c.was.nr }) : "";
  Diff.cover = (before, now) => {
    const a = before.cover || {}, b = now.cover || {}, x = f => (a[f] || "").trim(), y = f => (b[f] || "").trim();
    const rows = Object.entries(FIELDS).filter(([f]) => x(f) !== y(f)).map(([f, name]) => `<dt>${name}</dt><dd>${x(f) ? `<del>${esc(x(f))}</del> ` : ""}${y(f) ? `<ins>${esc(y(f))}</ins>` : ""}</dd>`);
    for (const [f, name] of [["image", T("Bild")], ["logo", T("Logo")]]) if (x(f) !== y(f)) rows.push(`<dt>${name}</dt><dd>${y(f) === "none" ? T("entfernt") : y(f) ? T("ausgetauscht") : T("wieder das Standardbild")}</dd>`);
    if (JSON.stringify(a.hide || {}) !== JSON.stringify(b.hide || {})) rows.push(`<dt>${T("Angaben")}</dt><dd>${T("Eingeblendete Zeilen geändert")}</dd>`);
    return `<dl class="dcover">${rows.join("")}</dl>`;
  };
  Diff.switch = () => `<div class="dswitch" role="group" aria-label="${T("Darstellung")}"><button type="button" data-split="" aria-pressed="${!Diff.split}">${T("Untereinander")}</button><button type="button" data-split="1" aria-pressed="${Diff.split}">${T("Nebeneinander")}</button></div>`;

  document.addEventListener("click", e => {
    const more = e.target.closest("[data-more]"), mode = e.target.closest("[data-split]");
    if (more) { const body = more.closest("tbody"); body.nextElementSibling.hidden = false; body.remove(); }
    if (!mode || Diff.split === !!mode.dataset.split) return;
    Diff.split = !!mode.dataset.split;
    try { localStorage.setItem("docsi-diff", Diff.split ? "split" : ""); } catch {}
    Diff.onSwitch?.();
    document.querySelector(`[data-split="${mode.dataset.split}"]`)?.focus({ preventScroll: true });
  });
}

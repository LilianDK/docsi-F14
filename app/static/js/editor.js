/* Das Feld, in dem ein Abschnitt geschrieben wird: Formatierung ist zu sehen, gespeichert wird die Schreibweise aus markdown.js.
   Editor.mount(el, text) macht aus einem Element ein solches Feld. el.value liest und setzt den Text wie bei einem gewöhnlichen Eingabefeld.
   Einfaches Tippen erledigt der Browser. Alles, was die Gliederung ändert, geschieht hier an Zeilen: Absatz, Überschrift, Listenpunkt, Kasten, Code. */
const Editor = {};
{
  const esc = Links.esc, INLINE = ["b", "i", "u", "s", "m", "c", "g"], all = new WeakMap();
  const len = l => l.runs.reduce((n, r) => n + r.t.length, 0), textOf = l => l.runs.map(r => r.t).join("");
  const isList = k => k === "ul" || k === "ol", solo = k => k === "code" || k === "note";   // Enter macht darin nur einen Umbruch
  const para = (runs = []) => ({ kind: "p", runs });
  const atom = l => !!l && Diagrams.is(l);   // Abbildung: ein Block, den man nur als Ganzes auswählt

  // ---------- Zeilen <-> Text ----------
  // Blöcke mit ihrer gespeicherten Schreibweise. Was niemand anfasst, wird später genau so zurückgeschrieben
  const parse = text => Markdown.paras(text).flatMap(p => {
    const rows = p.split("\n"), blocks = Markdown.blocks(p);
    return blocks.map((x, i) => ({
      glue: i > 0 && x.kind !== blocks[i - 1].kind, src: rows.slice(x.n, blocks[i + 1]?.n).join("\n"),
      lines: x.items ? x.items.map((t, j) => ({ kind: x.kind, runs: Markdown.pieces(t), ...(!j && x.start > 1 && { start: x.start }) }))
        : [{ kind: x.kind, runs: x.kind === "code" ? [{ t: x.t }] : Markdown.pieces(x.t), ...(x.tone && { tone: x.tone }), ...(x.lang && { lang: x.lang }) }]
    }));
  });
  const inline = runs => {
    const html = runs.map(r => Markdown.dress(r, r.m ? `<code>${esc(r.t)}</code>` : r.to ? `<a data-to="${esc(r.to)}">${esc(r.t)}</a>` : esc(r.t))).join("");
    return !html || runs.at(-1).t.endsWith("\n") ? html + "<br>" : html;
  };
  const TAG = { p: "p", h: "h3", code: "pre" };
  const html = (lines, glue) => {
    const x = lines[0], g = glue ? " data-glue" : "";
    if (isList(x.kind)) return `<${x.kind}${g}${x.start > 1 ? ` start="${x.start}"` : ""}>${lines.map(l => `<li>${inline(l.runs)}</li>`).join("")}</${x.kind}>`;
    if (atom(x)) return `<div class="atom" contenteditable="false" role="img" data-lang="${esc(x.lang)}" data-src="${esc(textOf(x))}" aria-label="${esc(Diagrams.label(textOf(x)))}"${g}></div>`;
    if (x.kind === "note") return `<blockquote class="callout ${x.tone}" data-tone="${x.tone}" data-name="${Markdown.TONES[x.tone]}"${g}><p>${inline(x.runs)}</p></blockquote>`;
    return `<${TAG[x.kind]}${x.kind === "h" ? ' class="sub"' : x.kind === "code" ? ` class="code" data-lang="${esc(x.lang || "")}" spellcheck="false"` : ""}${g}>${inline(x.runs)}</${TAG[x.kind]}>`;
  };

  // ---------- Seite -> Zeilen ----------
  const own = (el, on) => {
    const o = { ...on }, tag = el.tagName;
    if (tag === "STRONG" || tag === "B") o.b = 1;
    if (tag === "EM" || tag === "I") o.i = 1;
    if (tag === "U") o.u = 1;
    if (tag === "S" || tag === "STRIKE" || tag === "DEL") o.s = 1;
    if (tag === "CODE") o.m = 1;
    if (el.dataset.to) o.to = el.dataset.to;
    for (const c of el.classList) { const m = /^(ink|wash)-(\w+)$/.exec(c); if (m && Object.hasOwn(Markdown.INKS, m[2])) o[m[1] === "ink" ? "c" : "g"] = m[2]; }
    return o;
  };
  const runs = el => {
    const out = [];
    (function walk(node, on) {
      for (const n of node.childNodes) if (n.nodeType === 3) out.push({ ...on, t: n.data }); else if (n.tagName === "BR") out.push({ t: "\n", br: 1 }); else if (n.nodeType === 1) walk(n, own(n, on));
    })(el, {});
    if (out.at(-1)?.br) out.pop();   // steht nur da, damit die leere letzte Zeile eine Höhe hat
    return Markdown.merge(out);
  };
  // Oberste Elemente mit ihren Zeilen. Fremdes, das ein Browser hineingelegt hat, gilt als Absatz
  const groups = root => [...root.childNodes].filter(n => n.nodeType === 1 || n.data?.trim()).map(n => {
    if (n.nodeType === 3) return { el: n, lines: [para([{ t: n.data }])] };
    const k = n.tagName;
    if (k === "UL" || k === "OL") return { el: n, lines: [...n.children].map((li, i) => ({ kind: k.toLowerCase(), runs: runs(li), ...(!i && n.start > 1 && { start: n.start }) })) };
    if (k === "BLOCKQUOTE") return { el: n, lines: [{ kind: "note", tone: Markdown.TONES[n.dataset.tone] ? n.dataset.tone : "hinweis", runs: runs(n) }] };
    if (n.dataset.src !== undefined) return { el: n, lines: [{ kind: "code", lang: n.dataset.lang, runs: [{ t: n.dataset.src }] }] };
    if (k === "PRE") return { el: n, lines: [{ kind: "code", lang: n.dataset.lang || "", runs: [{ t: runs(n).map(r => r.t).join("") }] }] };
    return { el: n, lines: [{ kind: /^H\d$/.test(k) ? "h" : "p", runs: runs(n) }] };
  });
  const spots = root => [...root.childNodes].filter(n => n.nodeType === 1 || n.data?.trim()).flatMap(n => /^(UL|OL)$/.test(n.tagName) ? [...n.children] : n.tagName === "BLOCKQUOTE" ? [n.querySelector("p") || n] : [n]);
  // Je oberstes Element: gehört es ohne Leerzeile zum vorigen?
  const read = st => groups(st.el).flatMap((g, i) => g.lines.map((l, j) => ({ ...l, ...(!j && { first: 1 }), ...(!j && i && g.el.dataset?.glue !== undefined && { glue: 1 }) })));

  function text(st) {
    if (st.text !== null) return st.text;
    st.paras = [];
    let last = null;
    for (const { el, lines } of groups(st.el)) {
      const src = st.known.get(el.outerHTML) ?? Markdown.write(lines);
      if (!src.trim()) continue;
      const glue = last && el.dataset?.glue !== undefined && last.kind !== lines[0].kind && !/^\s/.test(src);
      if (glue) { const p = st.paras.at(-1); p.src += "\n" + src; p.els.push(el); } else st.paras.push({ src, els: [el] });
      last = lines[0];
    }
    return st.text = st.paras.map(p => p.src).join("\n\n");
  }

  // ---------- Markierung ----------
  function spot(st, node, offset) {
    const list = spots(st.el);
    if (node === st.el) { const n = st.el.childNodes[offset], i = n ? list.findIndex(s => n === s || n.contains?.(s)) : -1; return i < 0 ? { l: list.length - 1, o: list.length ? 1e9 : 0 } : { l: i, o: 0 }; }
    let l = list.findIndex(s => s === node || s.contains(node));
    if (l < 0) { l = list.findIndex(s => node.contains?.(s)); return { l: Math.max(0, l), o: 0 }; }
    const r = document.createRange(); r.selectNodeContents(list[l]); r.setEnd(node, offset);
    const cut = r.cloneContents(); let o = 0;
    (function walk(n) { for (const c of n.childNodes) if (c.nodeType === 3) o += c.length; else if (c.tagName === "BR") o++; else walk(c); })(cut);
    return { l, o };
  }
  const clamp = (lines, p) => { const l = Math.max(0, Math.min(p.l, lines.length - 1)); return { l, o: Math.min(p.o, lines[l] ? len(lines[l]) : 0) }; };
  function current(st, lines = read(st)) {
    const s = getSelection();
    if (!s.rangeCount || !st.el.contains(s.anchorNode)) return st.sel ? { a: clamp(lines, st.sel.a), b: clamp(lines, st.sel.b) } : { a: { l: 0, o: 0 }, b: { l: 0, o: 0 } };
    const r = s.getRangeAt(0);
    return { a: clamp(lines, spot(st, r.startContainer, r.startOffset)), b: clamp(lines, spot(st, r.endContainer, r.endOffset)) };
  }
  // Punkt in der Seite zu einer Stelle. Am Rand gilt das Stück davor, damit seine Auszeichnung weiterläuft
  function point(st, { l, o }, end) {
    const el = spots(st.el)[l];
    if (!el) return [st.el, 0];
    if (el.dataset.src !== undefined) return [st.el, [...st.el.childNodes].indexOf(el)];
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let n, last = null;
    while ((n = walk.nextNode())) { if (o < n.length || (o === n.length && (end || o))) return [n, o]; o -= n.length; last = n; }
    return last ? [last, last.length] : [el, 0];
  }
  function select(st, a, b = a) {
    st.sel = { a, b };
    if (document.activeElement !== st.el) st.el.focus({ preventScroll: true });
    const same = a.l === b.l && a.o === b.o, from = point(st, a, same), to = same ? from : point(st, b, true);
    getSelection().setBaseAndExtent(...from, ...to);
  }

  // ---------- Ändern ----------
  const snap = st => ({ html: st.el.innerHTML, sel: current(st) });
  function remember(st, typing) {
    const now = Date.now();
    if (typing && st.typing && now - st.typing < 1000) { st.typing = now; return; }
    st.typing = typing ? now : 0;
    st.undo.push(snap(st)); st.redo.length = 0;
    let size = 0; for (let i = st.undo.length; i--;) if ((size += st.undo[i].html.length) > 4e6 || st.undo.length - i > 200) { st.undo.splice(0, i + 1); break; }
  }
  function travel(st, from, to) {
    const s = from.pop();
    if (!s) return;
    to.push(snap(st)); st.el.innerHTML = s.html; st.typing = 0;
    select(st, s.sel.a, s.sel.b); changed(st);
  }
  function changed(st) { st.text = null; st.next = null; st.el.classList.toggle("blank", !st.el.textContent && st.el.children.length < 2 && st.el.firstElementChild?.tagName === "P"); st.busy = true; st.el.dispatchEvent(new Event("input", { bubbles: true })); st.busy = false; }

  // Nur austauschen, was anders ist: So bleibt beim Schreiben alles übrige stehen
  function draw(st, lines) {
    if (!lines.length || atom(lines.at(-1))) lines = [...lines, para()];   // unter einer Abbildung geht es immer weiter
    const parts = [];
    lines.forEach((l, i) => { const p = lines[i - 1]; if (p && isList(l.kind) && p.kind === l.kind && !l.first) parts.at(-1).push(l); else parts.push([l]); });
    const next = parts.map(p => html(p, p[0].glue)), old = [...st.el.childNodes], was = old.map(n => n.outerHTML ?? null);
    let s = 0, e = 0;
    while (s < next.length && s < was.length && next[s] === was[s]) s++;
    while (e < next.length - s && e < was.length - s && next.at(-1 - e) === was.at(-1 - e)) e++;
    for (const n of old.slice(s, old.length - e)) n.remove();
    const box = document.createElement("template"); box.innerHTML = next.slice(s, next.length - e).join("");
    st.el.insertBefore(box.content, st.el.childNodes[s] || null);
  }
  const cut = (l, from, to = 1e9) => { const out = []; let at = 0; for (const r of l.runs) { const a = Math.max(0, from - at), b = Math.min(r.t.length, to - at); if (b > a) out.push({ ...r, t: r.t.slice(a, b) }); at += r.t.length; } return out; };
  const bare = l => { const { first, glue, start, ...rest } = l; return rest; };

  // Abbildungen am Rand der Markierung: ganz ersetzen oder dahinter weiterschreiben, nie mit Text mischen
  function whole(lines, { a, b }) {
    lines = [...lines];
    if (a.l === b.l) { if (atom(lines[a.l])) { lines.splice(a.l + 1, 0, para()); a = b = { l: a.l + 1, o: 0 }; } return { lines, a, b }; }
    if (atom(lines[a.l])) { lines[a.l] = para(); a = { l: a.l, o: 0 }; }
    while (b.l > a.l && atom(lines[b.l])) { if (b.o) { lines[b.l] = para(); b = { l: b.l, o: 0 }; } else b = { l: b.l - 1, o: len(lines[b.l - 1]) }; }
    return { lines, a, b };
  }
  // Markierung durch Zeilen ersetzen. Die erste und die letzte verschmelzen mit dem, was davor und danach steht
  function put(st, fresh, lines = read(st), sel = current(st, lines)) {
    if (!lines.length) lines = [para()];
    const now = whole(lines, sel), { a, b } = now; lines = now.lines;
    const A = lines[a.l], B = lines[b.l], head = cut(A, 0, a.o), tail = cut(B, b.o);
    let mid;
    if (A.kind === "code") fresh = [{ kind: "code", runs: [{ t: fresh.map(textOf).join("\n") }] }];
    if (fresh.length < 2) mid = [{ ...A, runs: Markdown.merge([...head, ...(fresh[0]?.runs || []), ...tail]), ...(fresh[0] && !head.length && !tail.length && A.kind === "p" && { ...bare(fresh[0]) }) }];
    else {
      const [f, ...rest] = fresh, z = rest.pop();
      mid = [head.length || A.kind !== "p" ? { ...A, runs: Markdown.merge([...head, ...f.runs]) } : f, ...rest, { ...(tail.length && z.kind === "p" ? { ...bare(B) } : z), runs: Markdown.merge([...z.runs, ...tail]) }];
    }
    const last = a.l + mid.length - 1, o = len(mid.at(-1)) - tail.reduce((n, r) => n + r.t.length, 0);
    return { lines: [...lines.slice(0, a.l), ...mid, ...lines.slice(b.l + 1)], a: { l: last, o } };
  }
  function act(st, fn) {
    const lines = read(st), sel = current(st, lines), out = fn(lines.length ? lines : [para()], sel);
    if (!out) return;
    remember(st); draw(st, out.lines); select(st, out.a, out.b || out.a); changed(st);
  }
  const empty = ({ a, b }) => a.l === b.l && a.o === b.o;
  const typed = (st, t, marks) => act(st, (lines, sel) => {
    const near = cut(lines[sel.a.l], sel.a.o - 1, sel.a.o)[0], { t: _, to, ...on } = near || {};
    return put(st, t.split("\n\n").map(x => para([{ ...on, ...marks, t: x }])), lines, sel);
  });

  function enter(st) {
    act(st, (lines, sel) => {
      if (atom(lines[sel.a.l]) && empty(sel)) return { lines: [...lines.slice(0, sel.a.l), para(), ...lines.slice(sel.a.l)], a: { l: sel.a.l, o: 0 } };
      const m = empty(sel) ? { lines, a: sel.a } : put(st, [], lines, sel), { l, o } = m.a, x = m.lines[l], t = textOf(x);
      const swap = (...now) => [...m.lines.slice(0, l), ...now, ...m.lines.slice(l + 1)];
      if (solo(x.kind)) {
        // Zweimal Enter am Ende führt aus dem Kasten oder Codeblock heraus
        if (o === t.length && t.endsWith("\n")) return { lines: swap({ ...x, runs: cut(x, 0, o - 1) }, para()), a: { l: l + 1, o: 0 } };
        const near = cut(x, o - 1, o)[0] || {};
        return { lines: swap({ ...x, runs: Markdown.merge([...cut(x, 0, o), { ...near, to: 0, t: "\n" }, ...cut(x, o)]) }), a: { l, o: o + 1 } };
      }
      if (isList(x.kind) && !t) return { lines: swap(para()), a: { l, o: 0 } };
      const after = { ...bare(x), kind: x.kind === "h" && o ? "p" : x.kind, runs: cut(x, o) };
      return { lines: swap({ ...x, kind: x.kind === "h" && !o ? "p" : x.kind, runs: cut(x, 0, o) }, after), a: { l: l + 1, o: 0 } };
    });
  }
  // Löschen über Zeilengrenzen. false: Das kann der Browser selbst
  function erase(st, back) {
    const lines = read(st), sel = current(st, lines);
    if (!lines.length) return true;
    if (!empty(sel)) { if (sel.a.l === sel.b.l && !(sel.a.o === 0 && sel.b.o === len(lines[sel.a.l]))) return false; act(st, (l, s) => put(st, [], l, s)); return true; }
    const { l, o } = sel.a, x = lines[l];
    if (atom(x)) { act(st, () => ({ lines: [...lines.slice(0, l), ...lines.slice(l + 1)], a: { l: Math.max(0, Math.min(l, lines.length - 2)), o: 0 } })); return true; }
    if (back ? o > 0 : o < len(x)) return false;
    if (back && x.kind !== "p") { act(st, () => ({ lines: [...lines.slice(0, l), { ...bare(x), kind: "p" }, ...lines.slice(l + 1)], a: { l, o: 0 } })); return true; }
    const i = back ? l - 1 : l, p = lines[i], q = lines[i + 1];
    if (!p || !q) return true;
    if (atom(back ? p : q)) { act(st, () => ({ lines: len(x) ? lines : [...lines.slice(0, l), ...lines.slice(l + 1)], a: { l: back || !len(x) ? i : i + 1, o: 0 } })); return true; }   // erst auswählen, beim nächsten Mal weg
    act(st, () => {
      const drop = !len(q) ? [p] : !len(p) ? [q] : p.kind === "code" || q.kind === "code" ? null : [{ ...p, runs: Markdown.merge([...p.runs, ...q.runs]) }];
      return { lines: drop ? [...lines.slice(0, i), ...drop, ...lines.slice(i + 2)] : lines, a: { l: i, o: len(p) } };
    });
    return true;
  }

  // ---------- Einfügen aus Word, Web und anderen Feldern ----------
  function pasted(data) {
    const rich = data.getData("text/html"), plain = data.getData("text/plain").replace(/\r\n?/g, "\n");
    if (!rich) return parse(plain).flatMap(g => g.lines);
    const doc = new DOMParser().parseFromString(rich, "text/html"), mine = !!doc.querySelector("[data-docsi]"), out = [];
    if (mine) return groups(doc.querySelector("[data-docsi]")).flatMap(g => g.lines);
    let now = null;
    const line = (kind, more) => { now = { kind, runs: [], ...more }; out.push(now); return now; };
    const safe = h => /^(https?:\/\/[^\s()<>"]+|mailto:[^\s()<>"]+)$/i.test(h) ? h.replace(/^\w+/, x => x.toLowerCase()) : "";
    const marks = (el, on) => {
      const o = { ...on }, css = el.style, tag = el.tagName;
      if (/^(STRONG|B)$/.test(tag)) o.b = 1;
      if (css.fontWeight) o.b = css.fontWeight === "bold" || +css.fontWeight >= 600 ? 1 : 0;
      if (/^(EM|I|CITE)$/.test(tag) || css.fontStyle === "italic") o.i = 1;
      if (tag === "U" || (/underline/.test(css.textDecoration) && tag !== "A")) o.u = 1;
      if (/^(S|STRIKE|DEL)$/.test(tag) || /line-through/.test(css.textDecoration)) o.s = 1;
      if (/^(CODE|KBD|SAMP|TT)$/.test(tag)) o.m = 1;
      if (tag === "A" && safe(el.getAttribute("href") || "")) { o.to = safe(el.getAttribute("href")); o.u = 0; }
      return o;
    };
    (function walk(node, on, list) {
      for (const n of node.childNodes) {
        if (n.nodeType === 3) {
          const t = n.data.replace(/[ \t\n\r]+/g, " ");
          if (t.trim() || (now?.runs.length && t)) (now || line("p")).runs.push({ ...on, t: now?.runs.length ? t : t.trimStart() });
          continue;
        }
        if (n.nodeType !== 1 || /^(SCRIPT|STYLE|HEAD|TITLE|META|TEMPLATE|SVG|IMG|BUTTON)$/i.test(n.tagName) || /mso-list:\s*ignore/i.test(n.getAttribute("style") || "")) continue;
        const tag = n.tagName, word = /mso-list:\s*l\d/i.test(n.getAttribute("style") || "");
        if (tag === "BR") { if (now) now.runs.push({ t: "\n" }); continue; }
        if (tag === "PRE") { line("code", { runs: [{ t: n.textContent.replace(/\n$/, "") }] }); now = null; continue; }
        if (tag === "TR") { line("p", { runs: [{ t: [...n.cells].map(c => c.textContent.replace(/\s+/g, " ").trim()).join(" | ") }] }); now = null; continue; }
        if (tag === "UL" || tag === "OL") { walk(n, on, tag.toLowerCase()); now = null; continue; }
        const kind = /^H\d$/.test(tag) ? "h" : tag === "LI" ? list || "ul" : word ? (/^\s*\d/.test(n.textContent) ? "ol" : "ul") : /^(P|DIV|BLOCKQUOTE|SECTION|ARTICLE|TABLE|DT|DD|FIGCAPTION)$/.test(tag) ? "p" : null;
        if (!kind) { walk(n, marks(n, on), list); continue; }
        if (!(tag === "P" || tag === "DIV") || !(list && now && !now.runs.length)) line(kind);
        walk(n, kind === "h" ? {} : marks(n, on), kind === "p" ? list : null); now = null;
      }
    })(doc.body, {}, null);
    for (const l of out) {
      l.runs = Markdown.merge(l.runs);
      if (l.kind !== "code" && l.runs.length) { l.runs[0].t = l.runs[0].t.trimStart(); l.runs.at(-1).t = l.runs.at(-1).t.trimEnd(); l.runs = Markdown.merge(l.runs); }
    }
    return out.filter(l => textOf(l).trim());
  }
  const insert = (st, data) => { const fresh = pasted(data); if (fresh.length) act(st, (lines, sel) => put(st, fresh, lines, sel)); };
  // Beim Kopieren liegt der reine Text daneben, für andere Programme
  function copy(st, data) {
    const lines = read(st), { a, b } = current(st, lines);
    const part = lines.slice(a.l, b.l + 1).map((l, i, x) => ({ ...bare(l), runs: cut(l, i ? 0 : a.o, i === x.length - 1 ? b.o : 1e9) }));
    while (part.length > 1 && atom(part.at(-1)) && !part.at(-1).runs.length) part.pop();
    if (part.length === 1 && !atom(part[0])) part[0] = part[0].kind === "code" ? { kind: "p", runs: [{ t: textOf(part[0]) }] } : { kind: "p", runs: part[0].runs };
    data.setData("text/plain", part.map(textOf).join("\n"));
    data.setData("text/html", `<div data-docsi>${part.map(l => html([l])).join("")}</div>`);
  }

  // ---------- Für Leiste, Links und Schreibhilfe ----------
  const each = (st, fn) => act(st, (lines, sel) => ({ lines: lines.map((l, i) => i < sel.a.l || i > sel.b.l ? l : fn(l, i === sel.a.l ? sel.a.o : 0, i === sel.b.l ? sel.b.o : len(l))), a: sel.a, b: sel.b }));
  const picked = st => { const lines = read(st), sel = current(st, lines); return lines.slice(sel.a.l, sel.b.l + 1).flatMap((l, i, x) => l.kind === "code" ? [] : cut(l, i ? 0 : sel.a.o, i === x.length - 1 ? sel.b.o : 1e9)).filter(r => r.t.trim()); };
  // Was gerade gilt: { b, i, …, c, g, kind, tone }. Ohne Markierung zählt das Zeichen davor
  function state(st) {
    const lines = read(st), sel = current(st, lines), l = lines[sel.a.l] || para(), on = { kind: l.kind, tone: l.tone, empty: empty(sel) };
    const list = empty(sel) ? cut(l, sel.a.o - 1, sel.a.o).map(r => ({ ...r, ...st.next })) : picked(st);
    if (empty(sel) && !list.length && st.next) list.push(st.next);
    for (const k of INLINE) on[k] = list.length > 0 && list.every(r => r[k] && r[k] === list[0][k]) ? list[0][k] : 0;
    return on;
  }
  function mark(st, k, v = 1) {
    const now = state(st), value = now[k] === v ? 0 : v;
    if (now.empty) { st.next = { ...st.next, [k]: value }; select(st, current(st).a); return; }
    each(st, (l, a, b) => l.kind === "code" ? l : { ...l, runs: Markdown.merge([...cut(l, 0, a), ...cut(l, a, b).map(r => ({ ...r, [k]: value })), ...cut(l, b)]) });
  }
  const clear = st => each(st, (l, a, b) => l.kind === "code" ? l : { ...l, runs: Markdown.merge([...cut(l, 0, a), ...cut(l, a, b).map(r => ({ t: r.t, to: r.to })), ...cut(l, b)]) });
  function shape(st, kind, tone) {
    act(st, (lines, sel) => {
      const part = lines.slice(sel.a.l, sel.b.l + 1);
      if (part.some(atom)) return null;
      if (part.every(l => l.kind === kind && l.tone === tone)) kind = "p";
      let fresh;
      if (solo(kind)) {   // mehrere Zeilen werden ein Kasten oder ein Codeblock
        const joined = part.flatMap((l, i) => [...(i ? [{ t: "\n" }] : []), ...l.runs]);
        fresh = [{ kind, ...(kind === "note" && { tone }), runs: kind === "code" ? [{ t: joined.map(r => r.t).join("") }] : Markdown.merge(joined) }];
      } else fresh = part.flatMap(l => {
        if (!isList(kind) || !solo(l.kind)) return [{ ...bare(l), kind, tone: undefined }];
        let at = 0; return textOf(l).split("\n").map(t => { const from = at; at += t.length + 1; return { kind, runs: cut(l, from, from + t.length) }; });
      });
      const rest = lines.slice(sel.b.l + 1);
      if (isList(kind) && rest[0]?.kind === kind) rest[0] = bare(rest[0]);   // schließt an die Liste darunter an
      return { lines: [...lines.slice(0, sel.a.l), ...fresh, ...rest], a: solo(kind) && part.length > 1 ? { l: sel.a.l, o: len(fresh[0]) } : { l: sel.a.l, o: sel.a.o }, b: solo(kind) || fresh.length !== part.length ? undefined : sel.b };
    });
  }
  // Markierter Text und der Link darin, für das Fenster „Verlinken“
  function link(st) {
    const lines = read(st), sel = current(st, lines), l = lines[sel.a.l] || para();
    let from = sel.a.o, to = sel.b.l > sel.a.l ? len(l) : sel.b.o, old = null, at = 0;
    for (const r of l.runs) { const end = at + r.t.length; if (r.to && from <= end && to >= at && (from < end || to > at)) { old = r.to; let i = l.runs.indexOf(r), j = i, a = at, z = end; while (l.runs[i - 1]?.to === old) a -= l.runs[--i].t.length; while (l.runs[j + 1]?.to === old) z += l.runs[++j].t.length; from = a; to = z; break; } at = end; }
    const whole = textOf(l).slice(from, to);
    if (!old) { from += whole.length - whole.trimStart().length; to -= whole.length - whole.trimEnd().length; if (to < from) to = from; }
    const label = textOf(l).slice(from, to).split("\n")[0]; to = from + label.length;
    const back = () => select(st, { l: sel.a.l, o: from }, { l: sel.a.l, o: to });
    return {
      text: label, to: old, back,
      set(t, target) { back(); act(st, (lines, s) => { const { t: _, m, ...on } = cut(l, from, to)[0] || {}, same = t === label ? cut(l, from, to).map(r => ({ ...r, m: 0, to: target })) : [{ ...on, t, to: target }]; const o = put(st, [para(same)], lines, s); return o; }); }
    };
  }
  // Absätze, wie sie gespeichert sind, für die Hinweise beim Schreiben
  const find = (st, own) => { text(st); return st.paras.find(p => p.src.trim() === own.trim()); };
  function box(st, own) {
    const p = find(st, own); if (!p) return null;
    const a = p.els[0].getBoundingClientRect(), b = p.els.at(-1).getBoundingClientRect(), top = st.el.getBoundingClientRect().top;
    return { top: a.top - top, height: b.bottom - a.top };
  }
  function swap(st, own, src) {
    const p = find(st, own); if (!p) return;
    const list = groups(st.el), i = list.findIndex(g => g.el === p.els[0]), before = list.slice(0, i).reduce((n, g) => n + g.lines.length, 0), count = list.slice(i, i + p.els.length).reduce((n, g) => n + g.lines.length, 0);
    act(st, lines => { const fresh = parse(src).flatMap(g => g.lines.map((l, j) => ({ ...l, ...(!j && g.glue && { glue: 1 }) }))), l = before + fresh.length - 1; return { lines: [...lines.slice(0, before), ...fresh, ...lines.slice(before + count)], a: { l: Math.max(0, l), o: fresh.length ? len(fresh.at(-1)) : 0 } }; });
  }

  function fill(st, value) {
    const list = parse(value);
    st.known.clear(); st.undo.length = st.redo.length = 0; st.text = null; st.typing = 0; st.next = null; st.sel = null;
    st.el.innerHTML = list.map(g => html(g.lines, g.glue)).join("") || "<p><br></p>";
    if (atom(list.at(-1)?.lines[0])) st.el.insertAdjacentHTML("beforeend", "<p><br></p>");
    [...st.el.children].forEach((el, i) => list[i] && st.known.set(el.outerHTML, list[i].src));
    st.el.classList.toggle("blank", !list.length);
  }
  const KEYS = { b: ["b"], i: ["i"], u: ["u"] }, FORMAT = { formatBold: "b", formatItalic: "i", formatUnderline: "u", formatStrikeThrough: "s" };

  Editor.mount = (el, value) => {
    const st = { el, known: new Map(), undo: [], redo: [], text: null, paras: [], next: null, sel: null, typing: 0, busy: false };
    all.set(el, st);
    Object.assign(el, { contentEditable: "true", spellcheck: true });
    el.setAttribute("role", "textbox"); el.setAttribute("aria-multiline", "true");
    Object.defineProperty(el, "value", { configurable: true, get: () => text(st), set: v => fill(st, v) });
    fill(st, value);

    el.addEventListener("beforeinput", e => {
      const kind = e.inputType, stop = fn => { e.preventDefault(); fn?.(); };
      if (e.isComposing || kind === "insertCompositionText") return remember(st, true);
      if (kind === "historyUndo") return stop(() => travel(st, st.undo, st.redo));
      if (kind === "historyRedo") return stop(() => travel(st, st.redo, st.undo));
      if (kind === "insertParagraph") return stop(() => enter(st));
      if (kind === "insertLineBreak") return stop(() => typed(st, "\n"));
      if (kind.startsWith("format")) return stop(() => FORMAT[kind] && mark(st, FORMAT[kind]));
      if (kind === "insertFromPaste" || kind === "insertFromDrop" || kind === "deleteByCut" || kind === "deleteByDrag") return stop();
      if (kind === "insertText") {
        const lines = read(st), sel = current(st, lines), l = lines[sel.a.l] || para(), on = st.next;
        if (on || atom(l) || sel.a.l !== sel.b.l || /\n/.test(e.data || "")) return stop(() => typed(st, e.data || "", on));
        // „- “ und „1. “ am Zeilenanfang werden zur Liste
        const lead = e.data === " " && l.kind === "p" && empty(sel) ? /^(?:([-*•])|(\d{1,3})[.)])$/.exec(textOf(l).slice(0, sel.a.o)) : null;
        if (lead) return stop(() => act(st, x => ({ lines: x.map((y, i) => i === sel.a.l ? { kind: lead[1] ? "ul" : "ol", runs: cut(y, sel.a.o), ...(+lead[2] > 1 && { start: +lead[2] }) } : y), a: { l: sel.a.l, o: 0 } })));
      }
      if (kind.startsWith("delete") && erase(st, !/Forward/.test(kind))) return stop();
      remember(st, true);
    });
    el.addEventListener("input", e => {
      if (st.busy) return;
      st.text = null; st.next = null;
      // Was ein Browser an fremder Auszeichnung hineinlegt, gleich wieder glätten
      if (!e.isComposing && (!el.firstElementChild || el.querySelector("[style], font, div:not(.atom), b, i, strike, :scope > br") || [...el.childNodes].some(n => n.nodeType === 3))) { const lines = read(st), sel = current(st, lines); draw(st, lines); if (document.activeElement === el) select(st, clamp(lines, sel.a), clamp(lines, sel.b)); st.text = null; }
      el.classList.toggle("blank", !el.textContent && el.children.length < 2 && el.firstElementChild?.tagName === "P");
    }, true);
    const picture = data => { const f = [...data.files].find(f => f.type.startsWith("image/")); if (!f || data.getData("text/plain").trim()) return false; Editor.onPicture?.(el, f); return true; };
    el.addEventListener("blur", () => setTimeout(show, 0, st));
    el.addEventListener("paste", e => { e.preventDefault(); if (!picture(e.clipboardData)) insert(st, e.clipboardData); });
    for (const what of ["copy", "cut"]) el.addEventListener(what, e => { if (empty(current(st))) return; e.preventDefault(); copy(st, e.clipboardData); if (what === "cut") act(st, (l, s) => put(st, [], l, s)); });
    el.addEventListener("mousedown", e => {   // eine Abbildung anklicken wählt sie aus
      const at = e.target.closest?.(".atom"); if (!at || !el.contains(at)) return;
      e.preventDefault(); const l = spots(el).indexOf(at); select(st, { l, o: 0 });
    });
    el.addEventListener("dragstart", e => e.preventDefault());
    el.addEventListener("drop", e => {
      e.preventDefault();
      const p = document.caretPositionFromPoint?.(e.clientX, e.clientY), r = p ? { node: p.offsetNode, o: p.offset } : (x => x && { node: x.startContainer, o: x.startOffset })(document.caretRangeFromPoint?.(e.clientX, e.clientY));
      if (r && el.contains(r.node)) select(st, clamp(read(st), spot(st, r.node, r.o)));
      if (!picture(e.dataTransfer)) insert(st, e.dataTransfer);
    });
    el.addEventListener("keydown", e => {
      if (e.isComposing) return;
      const key = e.key.toLowerCase(), cmd = (e.ctrlKey || e.metaKey) && !e.altKey;
      if (cmd && key === "z") { e.preventDefault(); if (e.shiftKey) travel(st, st.redo, st.undo); else travel(st, st.undo, st.redo); }
      else if (cmd && key === "y") { e.preventDefault(); travel(st, st.redo, st.undo); }
      else if (cmd && !e.shiftKey && KEYS[key]) { e.preventDefault(); mark(st, ...KEYS[key]); Editor.onState?.(el); }
      else if (e.key === "ArrowDown" && !e.shiftKey && !cmd) {   // unter einem Kasten oder Codeblock am Ende geht es sonst nicht weiter
        const lines = read(st), { a } = current(st, lines);
        if (a.l === lines.length - 1 && !atom(lines[a.l]) && solo(lines[a.l].kind) && !textOf(lines[a.l]).slice(a.o).includes("\n")) { e.preventDefault(); act(st, x => ({ lines: [...x, para()], a: { l: x.length, o: 0 } })); }
      }
    });
    return el;
  };
  document.addEventListener("selectionchange", () => {
    const el = document.activeElement, st = all.get(el);
    if (!st || !el.contains(getSelection().anchorNode)) return;
    const sel = current(st);
    if (st.sel && (st.sel.a.l !== sel.a.l || st.sel.a.o !== sel.a.o || st.sel.b.o !== sel.b.o || st.sel.b.l !== sel.b.l)) st.next = null;
    st.sel = sel;
    show(st);
  });
  // Welche Abbildung ausgewählt ist, steht in ihrem Schattenbaum, nicht im Text. Ohne Markierung oder innerhalb einer Markierung
  const show = st => spots(st.el).forEach((n, i) => { n.shadowRoot?.querySelector("div")?.classList.toggle("on", !!st.sel && document.activeElement === st.el && (empty(st.sel) ? i === st.sel.a.l : i >= st.sel.a.l && (i < st.sel.b.l || (i === st.sel.b.l && st.sel.b.o > 0)))); });
  const by = fn => (el, ...more) => { const st = all.get(el); return st && fn(st, ...more); };
  Object.assign(Editor, { state: by(state), mark: by(mark), clear: by(clear), shape: by(shape), link: by(link), box: by(box), swap: by(swap), has: by((st, own) => !!find(st, own)), focus: by(st => { if (document.activeElement === st.el) st.sel = current(st); if (st.sel) select(st, st.sel.a, st.sel.b); else st.el.focus(); }) });
}

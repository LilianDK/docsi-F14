/* Fenster „Tabelle bearbeiten“. Gearbeitet wird an einer Kopie; erst „Übernehmen“ gibt sie zurück.
   Zellen auswählen: klicken, ziehen, Umschalt+Klick oder Umschalt+Pfeil. Strg+Z macht rückgängig. */
Tables.edit = (start, done) => {
  const $ = id => document.getElementById(id), box = $("table-box"), grid = $("table-grid"), esc = Links.esc;
  let t = Tables.copy(start), sel = [0, 0, 0, 0], past = [], future = [], typing = null, drag = false;
  const area = () => Tables.span(t.rows, sel);
  const say = s => { $("table-state").textContent = s || ""; };
  const td = (i, j) => { const [a, b] = Tables.origin(t.rows, i, j); return grid.querySelector(`[data-i="${a}"][data-j="${b}"]`); };
  const first = () => { const [i, j] = area(); return t.rows[i][j]; };

  const paint = () => {
    const [i1, j1, i2, j2] = area(), many = i1 !== i2 || j1 !== j2, c = first();
    for (const el of grid.querySelectorAll("[data-i]")) el.classList.toggle("sel", el.dataset.i >= i1 && el.dataset.i <= i2 && el.dataset.j >= j1 && el.dataset.j <= j2);
    grid.classList.toggle("many-sel", many);
    let joined = false; Tables.each(t, [i1, j1, i2, j2], x => { joined ||= !!(x.c || x.r); });
    const act = k => box.querySelector(`[data-act="${k}"]`);
    act("merge").disabled = !many || (!!c.c || !!c.r) && (c.c || 1) === j2 - j1 + 1 && (c.r || 1) === i2 - i1 + 1; act("split").disabled = !joined;
    act("undo").disabled = !past.length; act("redo").disabled = !future.length;
    for (const b of box.querySelectorAll("[data-align]")) b.setAttribute("aria-pressed", (c.a || "") === b.dataset.align);
    for (const b of box.querySelectorAll("[data-fill]")) b.setAttribute("aria-pressed", (c.f || 0) === +b.dataset.fill);
    act("bold").setAttribute("aria-pressed", !!c.b); act("code").setAttribute("aria-pressed", !!c.m);
    if (document.activeElement !== $("table-width")) $("table-width").value = t.widths[j1] ? Math.round(t.widths[j1]) : "";
  };
  const draw = focus => {
    grid.innerHTML = `${t.widths.length ? `<colgroup>${t.widths.map(w => `<col width="${w}%">`).join("")}</colgroup>` : ""}<tbody>${t.rows.map((r, i) => `<tr>${r.map((c, j) => {
      if (!c) return "";
      const end = j + (c.c || 1) - 1, cls = [i < t.head && "head", c.a && "a-" + c.a, c.b && "b", c.m && "m", c.f && "f-" + c.f].filter(Boolean).join(" ");
      return `<td data-i="${i}" data-j="${j}"${c.c ? ` colspan="${c.c}"` : ""}${c.r ? ` rowspan="${c.r}"` : ""} class="${cls}"><div contenteditable="plaintext-only" role="textbox" aria-multiline="true" aria-label="${T("Zeile {a}, Spalte {b}", { a: i + 1, b: j + 1 })}">${esc(c.t)}</div>${!i && end < r.length - 1 ? `<span class="grip" data-col="${end}"></span>` : ""}</td>`;
    }).join("")}</tr>`).join("")}</tbody>`;
    $("table-head").value = Math.min(t.head, 5); $("table-wide").checked = t.wide;
    if (document.activeElement !== $("table-caption")) $("table-caption").value = t.caption;
    paint();
    if (focus) focusCell(sel[0], sel[1]);
  };
  const focusCell = (i, j) => { const el = td(i, j)?.firstChild; if (!el) return; el.focus(); getSelection().selectAllChildren(el); getSelection().collapseToEnd(); };
  const keep = () => { past.push(JSON.stringify(t)); if (past.length > 100) past.shift(); future = []; typing = null; };
  const change = (next, note) => {
    if (!next) return say(note);
    say(); keep(); t = next;
    const h = t.rows.length - 1, w = t.rows[0].length - 1;
    sel = [Math.min(sel[0], h), Math.min(sel[1], w), Math.min(sel[2], h), Math.min(sel[3], w)];
    draw(true);
  };
  const step = (from, to) => { if (!from.length) return; to.push(JSON.stringify(t)); t = JSON.parse(from.pop()); typing = null; const h = t.rows.length - 1, w = t.rows[0].length - 1; sel = sel.map((v, k) => Math.min(v, k % 2 ? w : h)); draw(true); };

  const ACTS = {
    above: () => change(Tables.addRow(t, area()[0])), below: () => { const i = area()[2] + 1; change(Tables.addRow(t, i)); sel = [i, sel[1], i, sel[1]]; draw(true); },
    before: () => change(Tables.addCol(t, area()[1])), after: () => { const j = area()[3] + 1; change(Tables.addCol(t, j)); sel = [sel[0], j, sel[0], j]; draw(true); },
    norow: () => change(Tables.dropRows(t, area()[0], area()[2]), T("Eine Zeile muss bleiben.")), nocol: () => change(Tables.dropCols(t, area()[1], area()[3]), T("Eine Spalte muss bleiben.")),
    merge: () => change(Tables.merge(t, sel), T("Kopfzeilen und Inhalt lassen sich nicht verbinden.")), split: () => change(Tables.split(t, sel)),
    bold: () => change(Tables.set(t, sel, { b: first().b ? 0 : 1 })), code: () => change(Tables.set(t, sel, { m: first().m ? 0 : 1 })),
    undo: () => step(past, future), redo: () => step(future, past),
    auto: () => { change({ ...Tables.copy(t), widths: [] }); },
    latex: () => { const p = $("table-latex"); p.hidden = !p.hidden; if (!p.hidden) { $("table-code").value = Tables.toLatex(t); $("table-code").focus(); $("table-code").select(); } },
    copy: async () => { const f = $("table-code"); f.select(); let ok = false; try { await navigator.clipboard.writeText(f.value); ok = true; } catch { ok = document.execCommand("copy"); } say(ok ? T("LaTeX kopiert.") : T("Kopieren ist hier gesperrt. Der Text ist markiert, bitte Strg+C drücken.")); },
    read: () => {
      const r = Tables.fromLatex($("table-code").value);
      if (!r.table) return say(r.error);
      sel = [0, 0, 0, 0]; change(r.table); $("table-latex").hidden = true;
      say(r.dropped.length ? `${T("Übernommen. Nicht unterstützt, bitte prüfen:")} ${r.dropped.join(", ")}` : T("Aus LaTeX übernommen."));
    },
    cancel: () => box.close(),
    ok: () => { box.close(); done(Tables.norm(t)); }
  };
  box.onclick = e => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.act) ACTS[b.dataset.act]();
    if ("align" in b.dataset) change(Tables.set(t, sel, { a: b.dataset.align }));
    if ("fill" in b.dataset) change(Tables.set(t, sel, { f: +b.dataset.fill }));
  };
  // Knöpfe nehmen der Zelle nicht die Markierung weg
  box.onmousedown = e => { if (e.target.closest(".table-tools button")) e.preventDefault(); };
  $("table-head").onchange = e => { keep(); t = Tables.copy(t); t.head = Tables.border(t.rows, Math.min(+e.target.value, t.rows.length)); draw(); };
  $("table-wide").onchange = e => { keep(); t.wide = e.target.checked; paint(); };
  $("table-caption").oninput = e => { if (typing !== "caption") { keep(); typing = "caption"; paint(); } t.caption = e.target.value; };
  $("table-width").onchange = e => {
    const v = +e.target.value, j = area()[1], n = t.rows[0].length;
    if (!v) return ACTS.auto();
    if (n < 2) return;
    const w = t.widths.length ? [...t.widths] : measured(), p = Math.max(3, Math.min(v, 100 - 3 * (n - 1))), rest = 100 - w[j];
    change({ ...Tables.copy(t), widths: w.map((x, k) => k === j ? p : Math.round(x / rest * (100 - p) * 10) / 10) });
    e.target.value = p;
  };

  // Aktuelle Breiten am Bildschirm, aus Zellen ohne Verbindung
  const measured = () => {
    const n = t.rows[0].length, w = Array(n).fill(0);
    t.rows.forEach((r, i) => r.forEach((c, j) => { if (c && !c.c && !w[j]) w[j] = td(i, j).getBoundingClientRect().width; }));
    const known = w.filter(Boolean), rest = grid.getBoundingClientRect().width - known.reduce((a, b) => a + b, 0);
    return Tables.share(w.map(x => x || Math.max(20, rest / (n - known.length))));
  };
  grid.onpointerdown = e => {
    const g = e.target.closest(".grip");
    if (g) {
      e.preventDefault(); keep();
      const j = +g.dataset.col, w = t.widths.length ? [...t.widths] : measured(), x0 = e.clientX, full = grid.getBoundingClientRect().width, a = w[j], b = w[j + 1];
      g.setPointerCapture(e.pointerId);
      g.onpointermove = m => { const d = Math.max(3 - a, Math.min((m.clientX - x0) / full * 100, b - 3)); w[j] = Math.round((a + d) * 10) / 10; w[j + 1] = Math.round((b - d) * 10) / 10; t.widths = [...w]; let cg = grid.querySelector("colgroup"); if (!cg) { grid.insertAdjacentHTML("afterbegin", `<colgroup>${w.map(() => "<col>").join("")}</colgroup>`); cg = grid.querySelector("colgroup"); } w.forEach((x, k) => { cg.children[k].width = x + "%"; }); };
      g.onpointerup = () => draw();
      return;
    }
    const c = e.target.closest("td"); if (!c) return;
    const i = +c.dataset.i, j = +c.dataset.j;
    if (e.shiftKey) { e.preventDefault(); sel = [sel[0], sel[1], i, j]; } else { sel = [i, j, i, j]; drag = e.pointerType === "mouse"; if (e.target === c) { e.preventDefault(); focusCell(i, j); } }
    typing = null; paint();
  };
  grid.onpointerover = e => {
    const c = drag && e.buttons === 1 && e.target.closest("td"); if (!c) return;
    const i = +c.dataset.i, j = +c.dataset.j;
    if (i !== sel[2] || j !== sel[3]) { sel = [sel[0], sel[1], i, j]; paint(); getSelection().removeAllRanges(); }
  };
  box.onpointerup = () => { drag = false; };
  grid.onfocusin = e => { const c = e.target.closest("td"); if (!c || drag) return; const i = +c.dataset.i, j = +c.dataset.j, [a, b, x, y] = area(); if (i < a || i > x || j < b || j > y) { sel = [i, j, i, j]; paint(); } };
  grid.oninput = e => {
    const c = e.target.closest("td"), i = +c.dataset.i, j = +c.dataset.j, key = `${i},${j}`;
    if (typing !== key) { keep(); typing = key; paint(); }
    t.rows[i][j].t = c.firstChild.innerText.replace(/\n$/, "");
  };
  grid.onpaste = e => {
    const part = Tables.paste(e.clipboardData.getData("text/html"), e.clipboardData.getData("text/plain"));
    if (!part) return;
    e.preventDefault();
    const [i, j] = area();
    if (part.rows.length * part.rows[0].length > 20000) return say(T("Diese Tabelle ist zu groß."));
    change(Tables.insert(t, part, i, j)); sel = [i, j, i + part.rows.length - 1, j + part.rows[0].length - 1]; paint();
    say(T("{a} Zeilen und {b} Spalten eingefügt.", { a: part.rows.length, b: part.rows[0].length }));
  };
  grid.onkeydown = e => {
    const [i1, j1, i2, j2] = area(), many = i1 !== i2 || j1 !== j2, h = t.rows.length, w = t.rows[0].length;
    const go = (i, j) => { e.preventDefault(); [i, j] = Tables.origin(t.rows, i, j); sel = [i, j, i, j]; typing = null; paint(); focusCell(i, j); };
    if (e.key === "Tab") {
      if (e.shiftKey) { for (let k = i1 * w + j1 - 1; k >= 0; k--) if (t.rows[k / w | 0][k % w]) return go(k / w | 0, k % w); return; }
      for (let k = i1 * w + j1 + 1; k < h * w; k++) if (t.rows[k / w | 0][k % w]) return go(k / w | 0, k % w);
      change(Tables.addRow(t, h)); return go(h, 0);
    }
    if (e.key === "Enter" && !e.shiftKey && !e.altKey) { if (i2 + 1 < h) return go(i2 + 1, j1); change(Tables.addRow(t, h)); return go(h, j1); }
    const d = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key];
    if (d && e.shiftKey) { e.preventDefault(); sel = [sel[0], sel[1], Math.max(0, Math.min(h - 1, sel[2] + d[0])), Math.max(0, Math.min(w - 1, sel[3] + d[1]))]; return paint(); }
    if (d && (d[0] || many)) { const i = d[0] < 0 ? i1 - 1 : d[0] > 0 ? i2 + 1 : i1, j = d[1] < 0 ? j1 - 1 : d[1] > 0 ? j2 + 1 : j1; if (i >= 0 && i < h && j >= 0 && j < w && !(d[0] && !many && first().t.includes("\n"))) return go(i, j); }
    if (many && (e.key === "Delete" || e.key === "Backspace")) { e.preventDefault(); const n = Tables.copy(t); Tables.each(n, area(), c => { c.t = ""; }); change(n); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") { e.preventDefault(); ACTS.bold(); }
  };
  grid.oncopy = e => {
    const [i1, j1, i2, j2] = area();
    if (i1 === i2 && j1 === j2) return;
    e.preventDefault();
    const part = { caption: "", head: 0, widths: [], rows: t.rows.slice(i1, i2 + 1).map(r => r.slice(j1, j2 + 1)) };
    e.clipboardData.setData("text/plain", part.rows.map(r => r.map(c => { const s = c?.t || ""; return /[\t\n"]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; }).join("\t")).join("\n"));
    e.clipboardData.setData("text/html", Tables.html(part, esc, s => esc(s).replace(/\n/g, "<br>")));
  };
  box.onkeydown = e => {
    if (!(e.ctrlKey || e.metaKey) || e.target.id === "table-code") return;
    const k = e.key.toLowerCase();
    if (k === "z") { e.preventDefault(); e.shiftKey ? ACTS.redo() : ACTS.undo(); }
    if (k === "y") { e.preventDefault(); ACTS.redo(); }
  };
  // Escape schließt nur, wenn nichts verloren geht
  box.oncancel = e => { if (past.length) { e.preventDefault(); say(T("Es gibt Änderungen. Bitte „Übernehmen“ oder „Abbrechen“ wählen.")); } };
  $("table-latex").hidden = true; say();
  box.showModal(); draw(true);
};

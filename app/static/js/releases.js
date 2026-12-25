/* Menüpunkt „Releases“: Liste aller eingefrorenen Stände, Leseansicht eines Release und PDF */
const Releases = {
  current: null,   // id des offenen Release
  // Adressen: #releases, #release-<id>, #release-<id>-<Abschnitt>
  parse: hash => { const m = /^release-([0-9a-f]{32})(?:-(.+))?$/.exec(hash); return m && { id: m[1], topic: m[2] }; }
};
{
  const $ = id => document.getElementById(id), { esc, when, bookIcon } = Docs;
  const numbered = b => b.chapters.map((c, i) => ({ ...c, nr: `${i + 1}`, sections: (c.sections || []).map((s, j) => ({ ...s, nr: `${i + 1}.${j + 1}` })) }));

  const LISTS = "verzeichnisse", DELTA = "aenderungen";   // Adresse des Änderungsdokuments: #release-<id>-aenderungen
  const changed = id => {
    const c = Store.data.releases[id].since;
    return !c ? "Erste Version" : `<a class="delta-link" href="#release-${esc(id)}-${DELTA}">Änderungen gegenüber Release ${esc(c.n)}</a>${c.summary ? `: ${esc(c.summary)}` : ""}`;
  };
  // „Hieß vorher …“, „Vorher 6.3“
  const was = t => [t.kinds.includes("umbenannt") && `Hieß vorher „${t.was.title}“.`, t.was.nr !== t.nr && `Vorher ${t.was.nr}.`].filter(Boolean).join(" ");
  // Abschnitte, bei denen sich nur die Nummer verschoben hat, stehen gesammelt in einer Zeile
  const real = t => !t.kinds.includes("nummer");
  const renumbered = c => { const l = c.list.filter(t => !real(t)); return l.length ? `Nur neue Nummer, Inhalt gleich: ${l.map(t => `${t.title} (${t.was.nr} ist jetzt ${t.nr})`).join(", ")}.` : ""; };
  const piece = s => s.op ? `<${s.op}>${esc(s.t)}</${s.op}>` : esc(s.t);
  // Eigenes Dokument ganz vorne im Release
  const delta = (c, r) => {
    const old = c && Versions.book(c.from.id);
    return `<section class="delta${Diff.split ? " wide" : ""}"><h2 id="r-${DELTA}" tabindex="-1">Änderungen${c ? ` gegenüber Release ${esc(c.from.n)}` : ""}</h2>
    ${!c ? "<p>Erste Version. Es gibt noch kein früheres Release zum Vergleichen.</p>" : `
    <p>${c.list.length ? `${esc(c.summary)}. ` : c.title || c.cover || c.abbr ? "" : "Keine Änderungen. "}Verglichen mit <a href="#release-${esc(c.from.id)}">Release ${esc(c.from.n)}</a> vom ${esc(when(c.from.at))}.</p>
    ${c.title ? `<p>Das Buch hieß vorher „${esc(c.title)}“.</p>` : ""}${c.cover ? `<p>Das Deckblatt wurde geändert.</p>${old ? Diff.cover(old, Versions.book(r.id)) : ""}` : ""}${c.abbr ? "<p>Das Abkürzungsverzeichnis wurde geändert.</p>" : ""}
    ${old && c.list.some(real) ? Diff.switch() : ""}${c.list.some(real) ? `<ul>${c.list.filter(real).map(t => `<li>
      <div class="kinds">${t.kinds.map(k => `<span class="kind ${k}">${Changes.KINDS[k]}</span>`).join("")}</div>
      <div><a href="#release-${esc(t.nr ? r.id : c.from.id)}-${esc(t.id)}">${esc(t.nr || t.was.nr)} ${esc(t.title ?? t.was.title)}</a>
        ${t.nr ? "" : `<p class="was">Link führt in Release ${esc(c.from.n)}.</p>`}${t.was && t.nr && was(t) ? `<p class="was">${esc(was(t))}</p>` : ""}
        ${old ? Diff.topic(t, old, Versions.book(r.id)) : t.lines.map(l => `<p class="text line">${l.map(piece).join("")}</p>`).join("")}</div></li>`).join("")}</ul>` : ""}
    ${renumbered(c) ? `<p class="was">${esc(renumbered(c))}</p>` : ""}`}</section>`;
  };
  // Für den genauen Vergleich braucht es auch das ältere Release. Bis es da ist, stehen die mit eingefrorenen Änderungen da
  const redraw = () => { const id = Releases.current, box = document.querySelector("#release .delta"); if (id && box && Versions.book(id)) box.outerHTML = delta(Changes.of(id), Versions.book(id).release); };
  Diff.onSwitch = () => { if (Review.current) Review.draw(); else redraw(); };

  Releases.drawList = () => {
    const all = Versions.releases(), books = [...new Set(all.map(r => r.book))];
    $("release-list").innerHTML = books.map(id => {
      const list = all.filter(r => r.book === id).reverse(), b = { ...list[0], color: Versions.color(list[0]) };
      return `<section><h2>${bookIcon(b)}<span>${esc(b.title)}</span></h2><ul>${list.map((r, i) => `<li>
        <a href="#release-${esc(r.id)}">Release ${esc(r.n)}</a>
        <span class="meta">${i ? "" : '<span class="latest">Aktuell</span>'}${esc(when(r.at))}, ${esc(Team.name(r.who))}</span>${r.note ? `<p>${esc(r.note)}</p>` : ""}
        <p>${changed(r.id)}</p></li>`).join("")}</ul></section>`;
    }).join("") || `<p>Noch kein Release.${Store.books.some(b => b.level > 2) ? " Öffnen Sie in der Dokumentation ein Buch und klicken Sie auf „Release erstellen“." : ""}</p>`;
  };

  Releases.draw = () => {
    const b = Versions.book(Releases.current), r = b?.release;
    if (!b) {
      const id = Releases.current, f = Versions.loaded[id], known = !!Store.data.releases[id];
      if (known && !f) Versions.load(id);
      $("release").innerHTML = `<p class="loading">${known && !f?.error ? "Release wird geladen …" : esc(f?.error || "Dieses Release gibt es nicht.")} <a href="#releases">Alle Releases</a></p>`; return;
    }
    if (r.changes && !Versions.book(r.changes.from.id)) Versions.load(r.changes.from.id).then(redraw);
    const c = Changes.of(r.id), marks = new Map(c?.list.filter(t => t.nr && real(t)).map(t => [t.id, t.kinds]));
    // Hinweis am Abschnitt selbst, zurück zum Änderungsdokument
    const hint = t => marks.has(t.id) ? `<p class="hint"><a href="#release-${esc(r.id)}-${DELTA}">${marks.get(t.id).map(k => Changes.KINDS[k]).join(", ")} seit Release ${esc(c.from.n)}</a></p>` : "";
    const chapters = numbered(b), link = t => `#release-${r.id}-${t.id}`;
    const text = t => Chapter.reading(t, b), lists = Lists.html(b, "h3", id => `#release-${r.id}-${id}`);
    $("release").innerHTML = `<div class="rbar"><a href="#releases">Alle Releases</a><span class="spacer"></span>
        <button class="ask-open" type="button">Release fragen</button><button id="sphinx" type="button" title="Quelltext zum Bauen von HTML, PDF oder EPUB">Sphinx-Projekt</button><button id="pdf" class="go" type="button">PDF herunterladen</button><span id="pdf-state" role="status"></span></div>
      <header>${Covers.html(b, "release-title")}
        <p>Release ${esc(r.n)}, ${esc(when(r.at))}, erstellt von ${esc(Team.name(r.who))}</p>${r.note ? `<p class="text">${esc(r.note)}</p>` : ""}</header>
      <nav aria-label="Inhalt"><ol><li><a href="#release-${esc(r.id)}-${DELTA}"><b>Änderungen${c ? ` gegenüber Release ${esc(c.from.n)}` : ""}</b></a></li>${chapters.map(c => `<li><a href="${esc(link(c))}">${c.nr} ${esc(c.title)}</a></li>`).join("")}${lists ? `<li><a href="#release-${esc(r.id)}-${LISTS}">Verzeichnisse</a></li>` : ""}</ol></nav>
      ${delta(c, r)}
      ${chapters.map(c => `<section><h2 id="r-${esc(c.id)}" tabindex="-1">${c.nr} ${esc(c.title)}</h2>${hint(c)}${text(c)}
        ${c.sections.map(s => `<h3 id="r-${esc(s.id)}" tabindex="-1">${s.nr} ${esc(s.title)}</h3>${hint(s)}${text(s)}`).join("")}</section>`).join("")}
      ${lists ? `<section><h2 id="r-${LISTS}" tabindex="-1">Verzeichnisse</h2>${lists}</section>` : ""}`;
  };

  // PDF mit Deckblatt, Inhaltsverzeichnis und Seitenzahlen. pdfmake (0.2.20) liegt in vendor und wird erst beim ersten Mal geladen
  const load = src => new Promise((ok, no) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });
  const LIB = "vendor/";
  Releases.pdfLib = async () => { if (!window.pdfMake) { await load(LIB + "pdfmake.min.js"); await load(LIB + "vfs_fonts.js"); } };
  /* Farben aus design/theme.css, für das PDF als #rrggbb */
  const ink = Releases.ink = name => { const c = document.createElement("canvas").getContext("2d"); c.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--pdf-" + name).trim(); return c.fillStyle; };
  const INK = { del: { decoration: "lineThrough", color: ink("removed") }, ins: { bold: true, color: ink("added") } };
  const deltaPdf = c => [
    { text: c ? `Änderungen gegenüber Release ${c.from.n}` : "Änderungen", style: "h1", tocItem: true, pageBreak: "before" },
    { text: !c ? "Erste Version. Es gibt noch kein früheres Release zum Vergleichen." : `${c.list.length ? c.summary + ". " : c.title || c.cover || c.abbr ? "" : "Keine Änderungen. "}Verglichen mit Release ${c.from.n} vom ${when(c.from.at)}.`, margin: [0, 0, 0, 8] },
    ...(c?.title ? [{ text: `Das Buch hieß vorher „${c.title}“.`, margin: [0, 0, 0, 8] }] : []),
    ...(c?.cover ? [{ text: "Das Deckblatt wurde geändert.", margin: [0, 0, 0, 8] }] : []),
    ...(c?.abbr ? [{ text: "Das Abkürzungsverzeichnis wurde geändert.", margin: [0, 0, 0, 8] }] : []),
    ...(c?.list.some(t => t.lines.length) ? [{ text: ["Im Text: ", { text: "entfernt", ...INK.del }, ", ", { text: "neu", ...INK.ins }], style: "small" }] : []),
    ...(c?.list || []).filter(real).flatMap(t => [
      { text: [{ text: `${t.nr || t.was.nr} ${t.title ?? t.was.title}`, bold: true, ...(t.nr && { linkToDestination: t.id, color: ink("link") }) }, `   ${t.kinds.map(k => Changes.KINDS[k]).join(", ")}`], margin: [0, 12, 0, 2], headlineLevel: 2 },
      ...(t.was && t.nr && was(t) ? [{ text: was(t), style: "small" }] : []),
      ...t.lines.map(l => ({ text: l.flatMap((s, i) => [...(s.op === "ins" && l[i - 1]?.op === "del" ? [" "] : []), { text: s.t, ...INK[s.op] }]), margin: [10, 0, 0, 4] }))]),
    ...(c && renumbered(c) ? [{ text: renumbered(c), style: "small", margin: [0, 14, 0, 0] }] : [])
  ];
  const layout = (b, cover, drawn) => {
    const r = b.release;
    const rich = (p, cut = s => Links.parse(s)) => cut(p).map(s => { const g = s.to && Links.target(b, s.to); const lines = [s.u && "underline", s.s && "lineThrough"].filter(Boolean); return { text: s.t, ...(s.b && { bold: true }), ...(s.i && { italics: true }), ...(lines.length && { decoration: lines }), ...(s.c && { color: ink("ink-" + s.c) }), ...(s.g && { background: ink("wash-" + s.g) }), ...(s.m && { background: ink("code") }), ...(g && { color: ink("link"), ...(g.web ? { link: g.href } : { linkToDestination: g.id }) }) }; });
    const once = new Set(), anchor = id => once.has(id) ? {} : (once.add(id), { id });   // jede Sprungmarke darf es im PDF nur einmal geben
    const grid = (t, nr) => {
      const n = t.rows[0].length, side = { c: "center", r: "right" };
      const cell = (c, i) => c ? { text: rich(c.t), ...(c.c && { colSpan: c.c }), ...(c.r && { rowSpan: c.r }), ...(c.a && { alignment: side[c.a] }), bold: !!c.b || i < t.head, ...(c.f && { fillColor: ink("cell-" + c.f) }) } : {};
      return { headlineLevel: 9, wide: t.wide, stack: [{ text: Tables.label(t, nr), ...anchor(`tab-${nr}`), style: "small", margin: [0, 4, 0, 4] },
        { fontSize: n > 8 ? 7 : 8, margin: [0, 0, 0, 12], layout: "lightHorizontalLines", table: { headerRows: t.head, dontBreakRows: true, widths: t.widths.length ? t.widths.map(w => w + "%") : t.rows[0].map(() => t.wide || n > 7 ? "*" : "auto"), body: t.rows.map((r, i) => r.map(c => cell(c, i))) } }] };
    };
    const TONE = { hinweis: "tuerkis", tipp: "gruen", achtung: "rot" };
    const part = x => x.kind === "note" ? { margin: [0, 2, 0, 12], table: { widths: ["*"], body: [[{ fillColor: ink("wash-" + TONE[x.tone]), margin: [8, 5, 8, 6], stack: [{ text: Markdown.TONES[x.tone], bold: true, fontSize: 9.5 }, { text: rich(x.t, s => Markdown.pieces(s)) }] }]] },
        layout: { hLineWidth: () => 0, vLineWidth: i => i ? 0 : 2.5, vLineColor: () => ink("ink-" + TONE[x.tone]), paddingLeft: () => 0, paddingRight: () => 0, paddingTop: () => 0, paddingBottom: () => 0 } } : x.items ? { [x.kind]: x.items.map(i => ({ text: rich(i, s => Markdown.pieces(s)) })), ...(x.kind === "ol" && { start: x.start }), margin: [0, 0, 0, 8] }
      : x.kind === "h" ? { text: rich(x.t, s => Markdown.pieces(s)), bold: true, fontSize: 11.5, margin: [0, 8, 0, 4], headlineLevel: 2 }
      : Diagrams.is(x) && drawn.get(x.t)?.url ? { headlineLevel: 9, unbreakable: true, margin: [0, 4, 0, 12], stack: [{ image: drawn.get(x.t).url, fit: [Math.min(475, drawn.get(x.t).w * .8), 620] }, { text: Diagrams.caption(x.t, b), ...anchor(`fig-${figures.indexOf(x.t) + 1}`), style: "small", margin: [0, 6, 0, 0] }] }
      : Diagrams.is(x) && Diagrams.isPicture(x.t) ? { text: `${Diagrams.caption(x.t, b)} (Bild fehlt)`, ...anchor(`fig-${figures.indexOf(x.t) + 1}`), style: "small", margin: [0, 0, 0, 10] }
      : x.kind === "code" ? { margin: [0, 0, 0, 10], layout: "noBorders", table: { widths: ["*"], body: [[{ text: x.t, preserveLeadingSpaces: true, fontSize: 9, fillColor: ink("code"), margin: [6, 5, 6, 5] }]] } }
      : { text: rich(x.t, s => Markdown.pieces(s)), margin: [0, 0, 0, 8] };
    const body = t => Tables.flow(t).flatMap(x => x.table ? [grid(x.table, Tables.number(b, t.id, x.n))] : Markdown.blocks(x.p).map(part));
    // Verzeichnisse hinter dem Inhalt, mit Seitenzahlen. Diagramme, die sich nicht zeichnen lassen, haben keine Sprungmarke
    const { figures: shots, tables: grids, abbr } = Lists.of(b), figures = [...new Set(Diagrams.ofBook(b))];
    const directory = (name, rows) => rows.length ? [{ text: name, style: "h2", headlineLevel: 2 }, { layout: "noBorders", margin: [0, 0, 0, 12], table: { widths: ["*", "auto"], body: rows.map(x => [
      { text: x.label, linkToDestination: x.key, margin: [0, 1, 8, 1] }, { text: [{ pageReference: x.key }], alignment: "right", margin: [0, 1, 0, 1] }]) } }] : [];
    const directories = () => {
      const rows = [...directory("Abbildungen", shots.filter(x => once.has(x.key))), ...directory("Tabellen", grids),
        ...(abbr.length ? [{ text: "Abkürzungen", style: "h2", headlineLevel: 2 }, { layout: "noBorders", table: { widths: ["auto", "*"], body: abbr.map(a => [{ text: a.short, bold: true, margin: [0, 1, 12, 1] }, { text: Abbr.full(a), margin: [0, 1, 0, 1] }]) } }] : [])];
      return rows.length ? [{ text: "Verzeichnisse", style: "h1", pageBreak: "before" }, ...rows] : [];
    };
    // Breite Tabellen bekommen eigene Seiten im Querformat, danach geht es hochkant weiter
    const turn = list => list.forEach((x, i) => {
      const before = i > 0 && list[i - 1].wide;
      if (x.wide && !before) Object.assign(x, { pageOrientation: "landscape", pageBreak: "before" });
      if (!x.wide && before) Object.assign(x, { pageOrientation: "portrait", pageBreak: "before" });
    }) || list;
    const chapters = numbered(b).flatMap(c => [{ text: `${c.nr} ${c.title}`, id: c.id, style: "h1", tocItem: true, pageBreak: "before" }, ...body(c),
      ...c.sections.flatMap(s => [{ text: `${s.nr} ${s.title}`, id: s.id, style: "h2", tocItem: true, tocMargin: [14, 0, 0, 0], headlineLevel: 2 }, ...body(s)])]);
    return {
      info: { title: `${b.title}, Release ${r.n}`, creator: r.look?.brand || MARKE.name }, language: "de", pageSize: "A4", pageMargins: [60, 60, 60, 60],
      defaultStyle: { fontSize: 10.5, lineHeight: 1.3, color: ink("text") },
      styles: { h1: { fontSize: 20, bold: true, margin: [0, 0, 0, 10] }, h2: { fontSize: 13, bold: true, margin: [0, 12, 0, 4] }, small: { fontSize: 9, color: ink("muted") } },
      footer: (page, pages) => page === 1 ? "" : { columns: [{ text: [b.title, `Release ${r.n}`, Covers.of(b).level].filter(Boolean).join(", ") }, { text: `${page} / ${pages}`, alignment: "right" }], margin: [60, 20, 60, 0], fontSize: 8, color: ink("muted") },
      content: turn([
        ...cover,
        ...deltaPdf(Changes.of(r.id)),
        { toc: { title: { text: "Inhalt", style: "h1" } }, pageBreak: "before" },
        ...directories(),
        ...chapters
      ]),
      pageBreakBefore: (node, after) => node.headlineLevel === 2 && !after.length
    };
  };
  Releases.pdf = async id => {
    const b = Versions.book(id);
    await Releases.pdfLib();
    const cover = await Covers.pdf(b, ink), drawn = new Map();
    for (const source of Diagrams.ofBook(b)) drawn.set(source, await Diagrams.png(source, b.id));
    return new Promise((ok, no) => { try { pdfMake.createPdf(layout(b, cover, drawn)).getBlob(ok); } catch (e) { no(e); } });
  };
  $("release").addEventListener("click", async e => {
    if (e.target.id === "sphinx") {
      const { book, id } = Store.data.releases[Releases.current];
      $("pdf-state").textContent = "Wird erstellt …";
      try { await Api.save(Store.url(`/books/${book}/export?release=${id}`)); $("pdf-state").textContent = "Sphinx-Projekt gespeichert."; } catch (e) { $("pdf-state").textContent = e.text; }
    }
    if (e.target.id !== "pdf") return;
    const btn = e.target, state = $("pdf-state"), b = Versions.book(Releases.current);
    const filename = `${b.title} Release ${b.release.n}.pdf`.replace(/[\\/:*?"<>|]/g, "-");
    btn.disabled = true; state.textContent = "PDF wird erstellt …";
    try {
      Api.keep(await Releases.pdf(Releases.current), filename);
      state.textContent = "PDF gespeichert.";
    } catch { state.textContent = "Das PDF konnte nicht erstellt werden."; }
    btn.disabled = false;
  });
}

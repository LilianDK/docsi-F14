/* Menüpunkt „Releases“: Liste aller eingefrorenen Stände, Leseansicht eines Release und PDF */
const Releases = {
  current: null,   // id des offenen Release
  // Adressen: #releases, #release-<id>, #release-<id>-<Abschnitt>
  parse: hash => { const m = /^release-([0-9a-f]{32})(?:-(.+))?$/.exec(hash); return m && { id: m[1], topic: m[2] }; }
};
{
  const $ = id => document.getElementById(id), { esc, when } = Docs;
  const numbered = b => b.chapters.map((c, i) => ({ ...c, nr: `${i + 1}`, sections: (c.sections || []).map((s, j) => ({ ...s, nr: `${i + 1}.${j + 1}` })) }));

  const LISTS = "verzeichnisse", DELTA = "aenderungen";   // Adresse des Änderungsdokuments: #release-<id>-aenderungen
  // „Hieß vorher …“, „Vorher 6.3“
  const was = (t, say = T) => [t.kinds.includes("umbenannt") && say("Hieß vorher „{a}“.", { a: t.was.title }), t.was.nr !== t.nr && say("Vorher {a}.", { a: t.was.nr })].filter(Boolean).join(" ");
  // Abschnitte, bei denen sich nur die Nummer verschoben hat, stehen gesammelt in einer Zeile
  const real = t => !t.kinds.includes("nummer");
  const renumbered = (c, say = T) => { const l = c.list.filter(t => !real(t)); return l.length ? `${say("Nur neue Nummer, Inhalt gleich:")} ${l.map(t => say("{a} ({b} ist jetzt {c})", { a: t.title, b: t.was.nr, c: t.nr })).join(", ")}.` : ""; };
  Object.assign(Releases, { numbered, was, renumbered, real });   // auch für js/website.js
  const piece = s => s.op ? `<${s.op}>${esc(s.t)}</${s.op}>` : esc(s.t);
  // Eigenes Dokument ganz vorne im Release
  const delta = (c, r, b) => {
    const old = c && older(c.from.id, b);
    return `<section class="delta${Diff.split ? " wide" : ""}"><h2 id="r-${DELTA}" tabindex="-1">${T("Änderungen")}${c ? ` ${T("gegenüber Release {a}", { a: esc(c.from.n) })}` : ""}</h2>
    ${!c ? `<p>${T("Erste Version. Es gibt noch kein früheres Release zum Vergleichen.")}</p>` : `
    <p>${c.list.length ? `${esc(Changes.counted(c.summary))}. ` : c.title || c.cover || c.layout || c.abbr || c.concepts ? "" : T("Keine Änderungen.") + " "}${T("Verglichen mit")} <a href="#release-${esc(c.from.id)}">${T("Release {a}", { a: esc(c.from.n) })}</a> ${T("vom {a}.", { a: esc(when(c.from.at)) })}</p>
    ${c.title ? `<p>${T("Das Buch hieß vorher „{a}“.", { a: esc(c.title) })}</p>` : ""}${c.cover ? `<p>${T("Das Deckblatt wurde geändert.")}</p>${old ? Diff.cover(old, b) : ""}` : ""}${c.layout ? `<p>${T("Das Layout wurde geändert.")}</p>` : ""}${c.abbr ? `<p>${T("Das Abkürzungsverzeichnis wurde geändert.")}</p>` : ""}${c.concepts ? `<p>${esc(Changes.concepts(c.concepts, T))}</p>` : ""}
    ${old && c.list.some(real) ? Diff.switch() : ""}${c.list.some(real) ? `<ul>${c.list.filter(real).map(t => `<li>
      <div class="kinds">${t.kinds.map(k => `<span class="kind ${k}">${T(Changes.KINDS[k])}</span>`).join("")}</div>
      <div><a href="#release-${esc(t.nr ? r.id : c.from.id)}-${esc(t.id)}">${esc(t.nr || t.was.nr)} ${esc(t.title ?? t.was.title)}</a>
        ${t.nr ? "" : `<p class="was">${T("Link führt in Release {a}.", { a: esc(c.from.n) })}</p>`}${t.was && t.nr && was(t) ? `<p class="was">${esc(was(t))}</p>` : ""}
        ${old ? Diff.topic(t, old, b) : t.lines.map(l => `<p class="text line">${l.map(piece).join("")}</p>`).join("")}</div></li>`).join("")}</ul>` : ""}
    ${renumbered(c) ? `<p class="was">${esc(renumbered(c))}</p>` : ""}`}</section>`;
  };
  // Für den genauen Vergleich braucht es auch das ältere Release. Bis es da ist, stehen die mit eingefrorenen Änderungen da
  // Den Wortlaut vorher gibt es nur in derselben Sprache
  const older = (id, b) => { const o = Versions.book(id, b.language); return o?.language === b.language ? o : null; };
  const redraw = () => { const id = Releases.current, box = document.querySelector("#release .delta"); const b = id && box && Versions.book(id); if (b) Languages.in(b, () => { box.outerHTML = delta(Changes.of(id), b.release, b); }); };
  Diff.onSwitch = () => { if (Review.current) Review.draw(); else redraw(); };

  // ---------- Liste über alle Projekte ----------
  let all = null, only = { project: "", book: "" }, stamp = "";
  const options = (list, chosen, every) => `<option value="">${every}</option>${list.map(([id, name]) => `<option value="${esc(id)}"${id === chosen ? " selected" : ""}>${esc(name)}</option>`).join("")}`;
  const select = (key, label, list, every) => list.length > 1 ? `<label>${label}<select id="releases-${key}">${options(list, only[key], every)}</select></label>` : "";
  const names = pick => [...new Map(all.map(pick))].sort((a, b) => a[1].localeCompare(b[1], "de"));
  const row = r => { const what = esc(T("{a}, Release {b}, {c}", { a: r.title, b: r.n, c: r.project.name })); return `<tr data-id="${esc(r.id)}">
    <td data-l="${T("Release")}"><span><a href="#release-${esc(r.id)}" aria-label="${what}">${T("Release {a}", { a: esc(r.n) })}</a>${r.latest ? ` <span class="tag">${T("Aktuell")}</span>` : ""}</span></td>
    <td data-l="${T("Projekt")}">${esc(r.project.name)}</td><td data-l="${T("Buch")}">${esc(r.title)}</td><td data-l="${T("Datum")}">${esc(when(r.at))}</td>
    <td data-l="${T("Herunterladen")}"><span><button type="button" class="link" data-get="pdf" aria-label="${T("PDF")}: ${what}">${T("PDF")}</button><button type="button" class="link" data-get="website" aria-label="${T("Website")}: ${what}">${T("Website")}</button><button type="button" class="link" data-get="sphinx" aria-label="${T("Sphinx-Projekt")}: ${what}">${T("Sphinx")}</button></span></td></tr>`; };
  const say = text => { $("releases-state").textContent = text; };
  function table() {
    if (!all) return;
    const books = names(r => [r.book, r.title]), projects = names(r => [r.project.id, r.project.name]);
    if (!projects.some(p => p[0] === only.project)) only.project = "";
    if (!books.some(b => b[0] === only.book)) only.book = "";
    const list = all.filter(r => (!only.project || r.project.id === only.project) && (!only.book || r.book === only.book));
    const focus = document.activeElement?.id;
    $("release-list").innerHTML = !all.length ? `<p>${T("Noch kein Release.")}${Store.books.some(b => b.level > 2) ? ` ${T("Öffnen Sie in der Dokumentation ein Buch und klicken Sie auf „Release erstellen“.")}` : ""}</p>`
      : `<div class="rfilter">${select("project", T("Projekt"), projects, T("Alle Projekte"))}${select("book", T("Buch"), books, T("Alle Bücher"))}</div>
        ${list.length ? `<div class="scroll" tabindex="0" role="region" aria-label="${T("Releases")}"><table class="plain rlist"><thead><tr>${[T("Release"), T("Projekt"), T("Buch"), T("Datum"), T("Herunterladen")].map(h => `<th scope="col">${T(h)}</th>`).join("")}</tr></thead><tbody>${list.map(row).join("")}</tbody></table></div>` : `<p>${T("Kein Release passt zu dieser Auswahl.")}</p>`}`;
    if (focus?.startsWith("releases-")) $(focus)?.focus();
  }
  Releases.drawList = async fresh => {
    const now = Object.keys(Store.data.releases).join();
    if (!fresh && now === stamp) return;
    stamp = now;
    if (fresh) say("");
    try { all = await Api.json("GET", "releases"); table(); } catch (e) { say(e.text); }
  };
  $("release-list").addEventListener("change", e => { only[e.target.id.slice(9)] = e.target.value; table(); });
  $("release-list").addEventListener("click", async e => {
    const r = all?.find(r => r.id === e.target.closest("tr")?.dataset.id), button = e.target.closest("[data-get]");
    if (!r) return;
    if (e.target.closest("a") && r.project.id !== Store.project?.id) {   // anderes Projekt: erst dorthin wechseln
      e.preventDefault(); await Store.flush(); return Session.open(r.project.id, `release-${r.id}`);
    }
    if (!button) return;
    button.disabled = true; say(T("Wird erstellt …"));
    try {
      const url = `projects/${r.project.id}`;
      if (button.dataset.get === "sphinx") await Api.save(`${url}/books/${r.book}/export?release=${r.id}`);
      else { const b = Versions.frozen(r, await Api.json("GET", `${url}/releases/${r.id}`)); b.shelf = `${r.book}@${r.project.id}`; await (button.dataset.get === "website" ? Website.keep : keep)(b, r.project.name); }
      say(T("Gespeichert."));
    } catch (e) { say(e?.text || button.dataset.get === "pdf" ? T("Das PDF konnte nicht erstellt werden.") : T("Die Website konnte nicht erstellt werden.")); }
    button.disabled = false;
  });

  Releases.draw = () => { const b = Versions.book(Releases.current); Languages.in(b, () => show(b)); if (b?.layout) pages(b); };
  // One-Pager und Produktblatt: oben die Seiten, wie sie im PDF stehen
  async function pages(b) {
    const made = await Layout.make(b).catch(() => null), box = $("release-pages");
    if (made && box && Releases.current === b.release.id) box.innerHTML = made.pages.map((_, i) => `<div class="lpage">${Layout.svg(made, i)}</div>`).join("");
  }
  function show(b) {
    const r = b?.release;
    if (!b) {
      const id = Releases.current, f = Versions.loaded[id], known = !!Store.data.releases[id];
      if (known && !f) Versions.load(id);
      $("release").innerHTML = `<p class="loading">${known && !f?.error ? T("Release wird geladen …") : esc(f?.error || T("Dieses Release gibt es nicht."))} <a href="#releases">${T("Alle Releases")}</a></p>`; return;
    }
    if (r.changes && !Versions.loaded[r.changes.from.id]?.content) Versions.load(r.changes.from.id).then(redraw);
    const c = Changes.of(r.id), marks = new Map(c?.list.filter(t => t.nr && real(t)).map(t => [t.id, t.kinds]));
    // Hinweis am Abschnitt selbst, zurück zum Änderungsdokument
    const hint = t => marks.has(t.id) ? `<p class="hint"><a href="#release-${esc(r.id)}-${DELTA}">${marks.get(t.id).map(k => T(Changes.KINDS[k])).join(", ")} ${T("seit Release {a}", { a: esc(c.from.n) })}</a></p>` : "";
    const chapters = numbered(b), link = t => `#release-${r.id}-${t.id}`;
    const text = t => Chapter.reading(t, b), lists = Lists.html(b, "h3", id => `#release-${r.id}-${id}`);
    $("release").innerHTML = `<div class="rbar"><a href="#releases">${T("Alle Releases")}</a><span class="spacer"></span>${Languages.buttons(r.languages, b.language)}
        <button class="ask-open" type="button">${T("Release fragen")}</button><button id="sphinx" type="button" title="${T("Quelltext zum Bauen von HTML, PDF oder EPUB")}">${T("Sphinx-Projekt")}</button><button id="website" type="button" title="${T("Zum Öffnen im Browser, auch ohne Server und Internet")}">${T("Website")}</button><button id="pdf" class="go" type="button">${T("PDF herunterladen")}</button><span id="pdf-state" role="status"></span></div>
      <header>${Covers.html(b, "release-title")}
        <p>${T("Release {a}, {b}, erstellt von {c}", { a: esc(r.n), b: esc(when(r.at)), c: esc(Team.name(r.who)) })}</p>${b.language !== "de" ? `<p>${Languages.WHAT[b.language]}: ${Languages.state(r.languages[b.language])}</p>` : ""}${r.note ? `<p class="text">${esc(r.note)}</p>` : ""}</header>
      ${b.layout ? `<div class="lpages" id="release-pages"></div>` : ""}<nav aria-label="${T("Inhalt")}"><ol><li><a href="#release-${esc(r.id)}-${DELTA}"><b>${T("Änderungen")}${c ? ` ${T("gegenüber Release {a}", { a: esc(c.from.n) })}` : ""}</b></a></li>${chapters.map(c => `<li><a href="${esc(link(c))}">${c.nr} ${esc(c.title)}</a></li>`).join("")}${lists ? `<li><a href="#release-${esc(r.id)}-${LISTS}">${T("Verzeichnisse")}</a></li>` : ""}</ol></nav>
      ${Check.left(b.release)}
      ${delta(c, r, b)}
      ${chapters.map(c => `<section${T.doc}><h2 id="r-${esc(c.id)}" tabindex="-1">${c.nr} ${esc(c.title)}</h2>${hint(c)}${text(c)}
        ${c.sections.map(s => `<h3 id="r-${esc(s.id)}" tabindex="-1">${s.nr} ${esc(s.title)}</h3>${hint(s)}${text(s)}`).join("")}</section>`).join("")}
      ${lists ? `<section${T.doc}><h2 id="r-${LISTS}" tabindex="-1">${T.d("Verzeichnisse")}</h2>${lists}</section>` : ""}`;
  }

  // PDF mit Deckblatt, Inhaltsverzeichnis und Seitenzahlen. pdfmake (0.2.20) liegt in vendor und wird erst beim ersten Mal geladen
  const load = src => new Promise((ok, no) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });
  const LIB = "vendor/";
  Releases.pdfLib = async () => { if (!window.pdfMake) { await load(LIB + "pdfmake.min.js"); await load(LIB + "vfs_fonts.js"); } };
  /* Farben aus design/theme.css, für das PDF als #rrggbb */
  const ink = Releases.ink = name => { const c = document.createElement("canvas").getContext("2d"); c.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--pdf-" + name).trim(); return c.fillStyle; };
  const INK = { del: { decoration: "lineThrough", color: ink("removed") }, ins: { bold: true, color: ink("added") } };
  const deltaPdf = c => [
    { text: c ? `${T("Änderungen")} ${T("gegenüber Release {a}", { a: c.from.n })}` : T("Änderungen"), style: "h1", tocItem: true, pageBreak: "before" },
    { text: !c ? T("Erste Version. Es gibt noch kein früheres Release zum Vergleichen.") : `${c.list.length ? Changes.counted(c.summary) + ". " : c.title || c.cover || c.layout || c.abbr || c.concepts ? "" : T("Keine Änderungen.") + " "}${T("Verglichen mit")} Release ${c.from.n} ${T("vom {a}.", { a: when(c.from.at) })}`, margin: [0, 0, 0, 8] },
    ...(c?.title ? [{ text: T("Das Buch hieß vorher „{a}“.", { a: c.title }), margin: [0, 0, 0, 8] }] : []),
    ...(c?.cover ? [{ text: T("Das Deckblatt wurde geändert."), margin: [0, 0, 0, 8] }] : []),
    ...(c?.layout ? [{ text: T("Das Layout wurde geändert."), margin: [0, 0, 0, 8] }] : []),
    ...(c?.abbr ? [{ text: T("Das Abkürzungsverzeichnis wurde geändert."), margin: [0, 0, 0, 8] }] : []),
    ...(c?.concepts ? [{ text: Changes.concepts(c.concepts), margin: [0, 0, 0, 8] }] : []),
    ...(c?.list.some(t => t.lines.length) ? [{ text: [T("Im Text:") + " ", { text: T("entfernt"), ...INK.del }, ", ", { text: T("neu"), ...INK.ins }], style: "small" }] : []),
    ...(c?.list || []).filter(real).flatMap(t => [
      { text: [{ text: `${t.nr || t.was.nr} ${t.title ?? t.was.title}`, bold: true, ...(t.nr && { linkToDestination: t.id, color: ink("link") }) }, `   ${t.kinds.map(k => T(Changes.KINDS[k])).join(", ")}`], margin: [0, 12, 0, 2], headlineLevel: 2 },
      ...(t.was && t.nr && was(t) ? [{ text: was(t), style: "small" }] : []),
      ...t.lines.map(Changes.readable).map(l => ({ text: l.flatMap((s, i) => [...(s.op === "ins" && l[i - 1]?.op === "del" ? [" "] : []), { text: s.t, ...INK[s.op] }]), margin: [10, 0, 0, 4] }))]),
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
    const part = x => x.kind === "note" ? { margin: [0, 2, 0, 12], table: { widths: ["*"], body: [[{ fillColor: ink("wash-" + TONE[x.tone]), margin: [8, 5, 8, 6], stack: [{ text: T(Markdown.TONES[x.tone]), bold: true, fontSize: 9.5 }, { text: rich(x.t, s => Markdown.pieces(s)) }] }]] },
        layout: { hLineWidth: () => 0, vLineWidth: i => i ? 0 : 2.5, vLineColor: () => ink("ink-" + TONE[x.tone]), paddingLeft: () => 0, paddingRight: () => 0, paddingTop: () => 0, paddingBottom: () => 0 } } : x.items ? { [x.kind]: x.items.map(i => ({ text: rich(i, s => Markdown.pieces(s)) })), ...(x.kind === "ol" && { start: x.start }), margin: [0, 0, 0, 8] }
      : x.kind === "h" ? { text: rich(x.t, s => Markdown.pieces(s)), bold: true, fontSize: 11.5, margin: [0, 8, 0, 4], headlineLevel: 2 }
      : Diagrams.is(x) && drawn.get(x.t)?.url ? { headlineLevel: 9, unbreakable: true, margin: [0, 4, 0, 12], stack: [{ image: drawn.get(x.t).url, fit: [Math.min(475, drawn.get(x.t).w * .8), 620] }, { text: Diagrams.caption(x.t, b), ...anchor(`fig-${figures.indexOf(x.t) + 1}`), style: "small", margin: [0, 6, 0, 0] }] }
      : Diagrams.is(x) && Diagrams.isPicture(x.t) ? { text: `${Diagrams.caption(x.t, b)} ${T("(Bild fehlt)")}`, ...anchor(`fig-${figures.indexOf(x.t) + 1}`), style: "small", margin: [0, 0, 0, 10] }
      : x.kind === "code" ? { margin: [0, 0, 0, 10], layout: "noBorders", table: { widths: ["*"], body: [[{ text: x.t, preserveLeadingSpaces: true, fontSize: 9, fillColor: ink("code"), margin: [6, 5, 6, 5] }]] } }
      : { text: rich(x.t, s => Markdown.pieces(s)), margin: [0, 0, 0, 8] };
    const body = t => Tables.flow(t).flatMap(x => x.table ? [grid(x.table, Tables.number(b, t.id, x.n))] : Markdown.blocks(x.p).map(part));
    // Verzeichnisse hinter dem Inhalt, mit Seitenzahlen. Diagramme, die sich nicht zeichnen lassen, haben keine Sprungmarke
    const { figures: shots, tables: grids, abbr, terms } = Lists.of(b), figures = [...new Set(Diagrams.ofBook(b))];
    const directory = (name, rows) => rows.length ? [{ text: name, style: "h2", headlineLevel: 2 }, { layout: "noBorders", margin: [0, 0, 0, 12], table: { widths: ["*", "auto"], body: rows.map(x => [
      { text: x.label, linkToDestination: x.key, margin: [0, 1, 8, 1] }, { text: [{ pageReference: x.key }], alignment: "right", margin: [0, 1, 0, 1] }]) } }] : [];
    const directories = () => {
      const rows = [...directory(T("Abbildungen"), shots.filter(x => once.has(x.key))), ...directory(T("Tabellen"), grids),
        ...(abbr.length ? [{ text: T("Abkürzungen"), style: "h2", headlineLevel: 2 }, { layout: "noBorders", table: { widths: ["auto", "*"], body: abbr.map(a => [{ text: a.short, bold: true, margin: [0, 1, 12, 1] }, { text: Abbr.full(a), margin: [0, 1, 0, 1] }]) } }] : []),
        ...(terms.length ? [{ text: T("Begriffe"), style: "h2", headlineLevel: 2 }, ...terms.map(e => ({ margin: [0, 0, 0, 6], stack: [{ text: [{ text: e.name, bold: true }, e.short ? ` (${e.short})` : "", e.note ? `: ${e.note}` : ""] }, ...(e.links.length ? [{ text: e.links.join(", "), style: "small" }] : [])] }))] : [])];
      return rows.length ? [{ text: T("Verzeichnisse"), style: "h1", pageBreak: "before" }, ...rows] : [];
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
      info: { title: `${b.title}, Release ${r.n}`, creator: r.look?.brand || MARKE.name }, language: T.language, pageSize: "A4", pageMargins: [60, 60, 60, 60],
      defaultStyle: { fontSize: 10.5, lineHeight: 1.3, color: ink("text") },
      styles: { h1: { fontSize: 20, bold: true, margin: [0, 0, 0, 10] }, h2: { fontSize: 13, bold: true, margin: [0, 12, 0, 4] }, small: { fontSize: 9, color: ink("muted") } },
      footer: (page, pages) => page === 1 ? "" : { columns: [{ text: [b.title, `Release ${r.n}`, Covers.of(b).level].filter(Boolean).join(", ") }, { text: `${page} / ${pages}`, alignment: "right" }], margin: [60, 20, 60, 0], fontSize: 8, color: ink("muted") },
      content: turn([
        ...cover,
        ...deltaPdf(r.changes ?? null),
        { toc: { title: { text: T("Inhalt"), style: "h1" } }, pageBreak: "before" },
        ...directories(),
        ...chapters
      ]),
      pageBreakBefore: (node, after) => node.headlineLevel === 2 && !after.length
    };
  };
  Releases.pdf = async b => {
    if (b.layout) return (await Layout.pdf(b)).blob;
    await Releases.pdfLib();
    const code = b.language || "de", cover = await T.inExport(code, () => Covers.pdf(b, ink)), drawn = new Map();
    for (const source of Diagrams.ofBook(b)) drawn.set(source, await Diagrams.png(source, b.shelf || b.id));
    return new Promise((ok, no) => { try { pdfMake.createPdf(T.inExport(code, () => layout(b, cover, drawn))).getBlob(ok); } catch (e) { no(e); } });
  };
  const keep = async (b, project) => Api.keep(await Releases.pdf(b), `${project} ${b.title} Release ${b.release.n}${b.language === "en" ? " en" : ""}.pdf`.replace(/[\\/:*?"<>|]/g, "-"));
  $("release").addEventListener("click", async e => {
    if (e.target.id === "sphinx") {
      const { book, id } = Store.data.releases[Releases.current];
      $("pdf-state").textContent = T("Wird erstellt …");
      try { await Api.save(Store.url(`/books/${book}/export?release=${id}&language=${Versions.book(Releases.current).language}`)); $("pdf-state").textContent = T("Sphinx-Projekt gespeichert."); } catch (e) { $("pdf-state").textContent = e.text; }
    }
    if (e.target.id === "website") {
      const btn = e.target, state = $("pdf-state");
      btn.disabled = true; state.textContent = T("Website wird erstellt …");
      try { await Website.keep(Versions.book(Releases.current), Store.project.name); state.textContent = T("Website gespeichert. Entpacken und index.html öffnen."); } catch (e) { state.textContent = e?.text || T("Die Website konnte nicht erstellt werden."); }
      btn.disabled = false;
    }
    if (e.target.id !== "pdf") return;
    const btn = e.target, state = $("pdf-state"), b = Versions.book(Releases.current);
    btn.disabled = true; state.textContent = T("PDF wird erstellt …");
    try {
      await keep(b, Store.project.name);
      state.textContent = T("PDF gespeichert.");
    } catch { state.textContent = T("Das PDF konnte nicht erstellt werden."); }
    btn.disabled = false;
  });
}

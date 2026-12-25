/* Regal links, Wechsel zwischen den Seiten und Neuzeichnen, wenn sich etwas ändert */
{
  const { $, esc, store, bookIcon, when, books, find, num, openNotes } = Book;
  let open = null, query = "";   // aufgeklapptes Buch, Suche im Regal

  const label = (b, c, s) => `<span class="num">${num(b, c, s)}</span> <span${T.doc}>${esc((s || c).title)}</span>`;
  const badge = c => {
    const n = openNotes(c);
    return n ? `<span class="badge" title="${T("Offene Kommentare")}" aria-label="${T("{a} offene Kommentare", { a: n })}">${n}</span>` : "";
  };
  const hit = (b, c) => [b.title, c.title, ...c.text.map(p => Links.plain(Markdown.bare(p))), ...Tables.of(c).flatMap(x => Tables.lines(x)), ...(c.sections || []).flatMap(s => [s.title, ...s.text.map(p => Links.plain(Markdown.bare(p))), ...Tables.of(s).flatMap(x => Tables.lines(x))])].join(" ").toLowerCase().includes(query);

  // Auf- und zugeklappte Kapitel. Ohne eigene Wahl ist nur das aktuelle offen
  const folds = new Map();
  const unfolded = c => folds.get(c.id) ?? c.id === S.current;
  const cur = (is, what) => S.view === "docs" && is ? ` aria-current="${what}"` : "";
  const chapterRow = (b, c) => `<li><div class="row">${c.sections ? `<button type="button" class="fold" id="fold-${c.id}" data-fold="${c.id}" aria-expanded="${unfolded(c)}" aria-label="${T("Unterkapitel von {a}", { a: esc(c.title) })}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button>` : ""}
    <a href="#${c.id}"${cur(c.id === S.current, "page")}>${label(b, c)}${badge(c)}</a></div>${c.sections && unfolded(c) ? `<ul>${c.sections.map(s => `<li><a href="#${s.id}"${cur(s.id === S.section, "location")}>${label(b, c, s)}</a></li>`).join("")}</ul>` : ""}</li>`;

  function drawBooks() {
    const rows = books().map(b => ({ b, list: query ? b.chapters.filter(c => hit(b, c)) : b.chapters })).filter(r => r.list.length);
    $("books").innerHTML = rows.map(({ b, list }) => Languages.in(b, () => {
      const isOpen = !!query || open === b.id;
            return `<li><button class="book" type="button" id="book-${b.id}" data-id="${b.id}" title="${T("{a}, {b} Kapitel", { a: esc(b.title), b: b.chapters.length })}" aria-expanded="${isOpen}">${bookIcon(b)}<span><b${T.doc}>${esc(b.title)}</b>${query ? `<small>${T("{a} Treffer", { a: list.length })}</small>` : ""}</span></button>
        ${isOpen ? `<ul class="chapters" >${query ? "" : `<li><div class="row"><a href="#deckblatt-${b.id}"${S.view === "cover" && Covers.current === b.id ? ' aria-current="page"' : ""}><span class="num"></span> <span>${T("Deckblatt")}</span></a></div></li>${b.layout && b.level > 2 ? `<li><div class="row"><a href="#layout-${b.id}"${S.view === "layout" && Layout.current === b.id ? ' aria-current="page"' : ""}><span class="num"></span> <span>${T("Layout")}</span></a></div></li>` : ""}`}${list.map(c => chapterRow(b, c)).join("")}${!query && Lists.any(b) ? `<li><div class="row"><a href="#verzeichnisse-${b.id}"${S.view === "lists" && Lists.current === b.id ? ' aria-current="page"' : ""}><span class="num"></span> <span>${T("Verzeichnisse")}</span></a></div></li>` : ""}${query ? "" : `<li><div class="row"><a href="#begriffe-${b.id}"${S.view === "concepts" && Concepts.current === b.id ? ' aria-current="page"' : ""}><span class="num"></span> <span>${T("Begriffsmodell")}</span></a></div></li>${b.level > 2 ? `<li><div class="row"><a href="#aufbau-${b.id}"${S.view === "outline" && Outline.current === b.id ? ' aria-current="page"' : ""}><span class="num"></span> <span>${T("Aufbau")}</span></a></div></li>` : ""}${Fill.offer(b) || S.view === "fill" && Fill.current === b.id ? `<li><div class="row"><a href="#befuellen-${b.id}"${S.view === "fill" && Fill.current === b.id ? ' aria-current="page"' : ""}><span class="num"></span> <span>${T("Initial befüllen")}</span></a></div></li>` : ""}${b.level > 2 ? `<li><div class="row"><a href="#uebersetzen-${b.id}"${S.view === "translate" && Languages.current === b.id ? ' aria-current="page"' : ""}><span class="num"></span> <span>${T("Übersetzen")}</span></a></div></li>` : ""}`}</ul>` : ""}</li>`;
    })).join("");
    $("none").textContent = !Store.project ? "" : Store.books.length ? T("Kein Kapitel gefunden.") : T("Für Ihr Konto gibt es hier fertige Releases.");
    $("none").hidden = rows.length > 0;
  }

  // Kapitel zeigen; gibt es das nicht, zuletzt gelesenes oder erstes Kapitel
  function show(id, jump) {
    const release = Releases.parse(id);
    Covers.current = Covers.parse(id);
    if (!books().some(b => b.id === Covers.current)) Covers.current = null;
    Lists.current = books().find(b => b.id === Lists.parse(id))?.id || null;
    Concepts.current = books().find(b => b.id === Concepts.parse(id))?.id || null;
    Outline.current = books().find(b => b.id === Outline.parse(id) && Store.level(b.id) > 2)?.id || null;
    Layout.current = books().find(b => b.id === Layout.parse(id) && b.layout && Store.level(b.id) > 2)?.id || null;
    Fill.current = books().find(b => b.id === Fill.parse(id) && b.id !== "kern" && Store.level(b.id) > 2 && Store.level("kern") > 1)?.id || null;
    Languages.current = books().find(b => b.id === Languages.parse(id) && Store.level(b.id) > 2)?.id || null;
    Review.current = books().find(b => b.id === Review.parse(id) && Store.level(b.id) > 2)?.id || null;
    Sheets.current = Store.level("kern") > 2 ? Sheets.parse(id) : null;
    const { admin } = Store.me, pages = { projekte: "projects", konto: "account", ...(Store.books.some(b => b.level > 2) && { woerter: "terms" }), ...(Store.books.some(b => b.level > 2) && { eingang: "inbox" }), ...(Store.level("kern") > 2 && { abgleich: "sheets" }), ...(admin && { zugriff: "access", suche: "rag", zielgruppen: "users" }) };
    S.view = Covers.current ? "cover" : Lists.current ? "lists" : Concepts.current ? "concepts" : Outline.current ? "outline" : Layout.current ? "layout" : Fill.current ? "fill" : Languages.current ? "translate" : Review.current ? "review" : Sheets.current ? "sheets" : pages[id] || (id === "releases" ? "releases" : release ? "release" : Store.books.length ? "docs" : Store.project ? "releases" : "projects");
    for (const v of ["docs", "cover", "lists", "concepts", "outline", "layout", "fill", "translate", "review", "users", "releases", "release", "projects", "access", "account", "terms", "inbox", "sheets", "rag"]) $(v).hidden = v !== S.view;
    $("nav-docs").hidden = $("search").hidden = !Store.books.length; $("nav-releases").hidden = !Store.project; $("nav-user").hidden = !admin || !Store.project; $("nav-sheets").hidden = !Store.project?.source?.sheets;
    for (const [nav, on] of [["nav-project", ["projects", "access", "terms", "rag"].includes(S.view)], ["nav-docs", ["docs", "cover", "lists", "concepts", "outline", "layout", "fill", "translate", "review"].includes(S.view)], ["nav-releases", S.view.startsWith("release")], ["nav-user", S.view === "users"], ["nav-inbox", S.view === "inbox"], ["nav-sheets", S.view === "sheets"]]) $(nav).toggleAttribute("aria-current", on);
    $("mark-btn").hidden = true;
    if (S.view !== "docs") {
      $("since").hidden = $("freeze").hidden = true;
      const same = S.view === "release" && Releases.current === release.id;
      Releases.current = release?.id || null;
      ({ projects: Projects, access: Access, account: Account, inbox: Inbox, sheets: Sheets, terms: Terms, rag: Rag })[S.view]?.show();
      if (S.view === "releases") Releases.drawList(true);
      if (S.view === "release" && (!same || !$("release-title"))) Releases.draw();
      if (S.view === "cover") { open = Covers.current; Covers.draw(); }
      if (S.view === "lists") { open = Lists.current; Lists.draw(); if (jump) $("lists-title").focus({ preventScroll: true }); }
      if (S.view === "concepts") { open = Concepts.current; Concepts.show(); if (jump) $("concepts-title").focus({ preventScroll: true }); }
      if (S.view === "outline") { open = Outline.current; Outline.show(); if (jump) $("outline-title").focus({ preventScroll: true }); }
      if (S.view === "layout") { open = Layout.current; Layout.show(); if (jump) $("layout-title").focus({ preventScroll: true }); }
      if (S.view === "fill") { open = Fill.current; Fill.show(); if (jump) $("fill-title").focus({ preventScroll: true }); }
      if (S.view === "translate") { open = Languages.current; Languages.show(); if (jump) $("translate-title").focus({ preventScroll: true }); }
      if (S.view === "review") { open = Review.current; Review.show(); }
      drawBooks(); Docs.onShow?.();
      const goal = release?.topic && $("r-" + release.topic);
      if (goal) { goal.focus({ preventScroll: true }); goal.scrollIntoView(); }
      else if (jump) scrollTo(0, 0);
      return;
    }
    Releases.current = null;
    const f = find(id) || find(store.get("last")) || find(books()[0].chapters[0].id);
    if (f.c.id !== S.current) { folds.delete(f.c.id); Notes.leave(); }
    S.current = f.c.id; S.section = f.sec || null; open = f.b.id;
    $("nav-docs").href = "#" + S.current;
    store.set("last", S.current);
    S.editing = false; S.commenting = null; S.active = null; $("mark-btn").hidden = true;
    drawBooks(); Chapter.draw(); Chapter.drawVersion(); Docs.onShow?.();
    Docs.onChapter?.(f.b.id);
    if (S.goal) { const g = S.goal; S.goal = null; return Notes.go(g.topic, g.id); }
    if (S.section) { $(S.section).focus({ preventScroll: true }); $(S.section).scrollIntoView(); }
    else if (jump) {
      $("title").focus({ preventScroll: true });
      if (matchMedia("(max-width: 640px)").matches) $("reader").scrollIntoView(); else scrollTo(0, 0);
    }
  }

  $("search").addEventListener("input", e => { query = e.target.value.trim().toLowerCase(); drawBooks(); });
  $("books").addEventListener("click", e => {
    const fold = e.target.closest(".fold")?.dataset.fold, here = e.target.closest('.row a[aria-current="page"]');
    // Pfeil oder das schon offene Kapitel noch einmal anklicken: auf- oder zuklappen
    if (fold || (here && !S.section)) {
      const id = fold || S.current;
      e.preventDefault();
      folds.set(id, !(folds.get(id) ?? id === S.current));
      drawBooks(); (fold ? $("fold-" + id) : document.querySelector('.row a[aria-current="page"]')).focus();
      return;
    }
    const btn = e.target.closest(".book");
    if (!btn || query) return;
    const id = btn.dataset.id;
    open = open === id ? null : id;
    drawBooks(); $(btn.id).focus();
  });
  // Neues von anderen oder vom Speicher: nur das austauschen, woran hier gerade niemand schreibt
  function refresh() {
    if (!Store.me) return;
    $("nav-project").firstChild.textContent = Store.project?.name || T("Projekte");
    if (S.view === "projects") Projects.draw();
    if (S.view === "releases") Releases.drawList();
    if (S.view === "release" && !$("release-title")) show(location.hash.slice(1));   // Speicher hat erst jetzt geantwortet
    if (S.view === "cover") { if (books().some(b => b.id === Covers.current)) Covers.draw(); else show(null); }
    if (S.view === "lists") Lists.draw();
    if (S.view === "outline") Outline.refresh();
    if (S.view === "layout") { if (books().some(b => b.id === Layout.current && b.layout)) Layout.refresh(); else show(null); }
    if (!S.current || S.view !== "docs") return drawBooks();
    const focus = document.activeElement?.id, f = find(S.current);
    if (!f) return show(null);
    drawBooks();
    Chapter.refresh(f);
    if (focus && document.activeElement?.id !== focus) $(focus)?.focus({ preventScroll: true });
  }
  Store.listeners.push(refresh);
  // Schrift und Daten kommen nach dem ersten Zeichnen und verschieben den Text. Bis jemand selbst etwas tut, beim Ziel bleiben
  let settled = false;
  for (const e of ["wheel", "touchstart", "pointerdown", "keydown"]) addEventListener(e, () => { settled = true; }, { once: true, passive: true });
  const settle = () => { const goal = S.view === "docs" ? S.section : S.view === "release" && /^release-[0-9a-f]+-(.+)$/.exec(location.hash.slice(1))?.[1]; if (goal && !settled) $(S.view === "docs" ? goal : "r-" + goal)?.scrollIntoView(); };
  Store.listeners.push(settle);
  document.fonts?.ready.then(settle);
  addEventListener("hashchange", () => Store.me && show(location.hash.slice(1), true));

  // Für Releases und Chat. book() ist immer genau das eine offene Buch oder Release
  window.Docs = {
    esc, when, bookIcon, books, sheet: Chapter.sheet, onShow: null, onChapter: null, refresh, drawBooks,
    book: () => S.view === "release" ? Versions.book(Releases.current) : S.view === "docs" && S.current ? find(S.current).b : null,
    // Abschnitte des offenen Buchs mit Nummer und Überschrift
    topics: () => { const { b } = find(S.current); return b.chapters.flatMap(c => [c, ...(c.sections || [])].map(t => ({ id: t.id, nr: num(b, c, t === c ? null : t), title: t.title }))); },
    start() { refresh(); show(location.hash.slice(1)); }
  };
}

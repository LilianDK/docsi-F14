/* Kommentare neben dem Text: Hervorhebungen, Spalte, Antworten und der Knopf an der Markierung */
const Notes = {};
{
  const { $, esc, store, when, find, threads, openNotes } = Book;
  // Kommentarspalte: offen, wenn es im Kapitel offene Kommentare gibt, und beim Schreiben wegen der Hinweise.
  // closed: von Hand zugeklappt, das bleibt so, auch in anderen Kapiteln. opened: hier von Hand geöffnet. peek: kurz offen, weil man einen Kommentar ansieht
  let closed = store.get("notes") === "zu", opened = false, peek = false;
  const drafts = {};          // angefangene Kommentare je Topic

  // Markierter Text in der Seite, solange die Maus oder der Finger ihn hält
  const selection = () => {
    const sel = getSelection();
    return sel.rangeCount && !sel.isCollapsed && $("chapter").contains(sel.anchorNode) ? sel.getRangeAt(0) : null;
  };

  // Hervorhebungen im Text setzen. found: Kommentar-id -> Position oder null, wenn die Stelle nicht mehr da ist
  const found = {};
  let marked = "";
  function drawMarks() {
    if (S.editing || none()) { marked = ""; return; }
    const jobs = [...document.querySelectorAll(".topic")].map(el => {
      const { text } = Anchors.read(el);
      const list = threads(el.dataset.topic).filter(k => k.quote);
      for (const k of list) found[k.id] = Anchors.find(k, text);
      const marks = list.filter(k => (!k.done || (k.id === S.active && !isFolded())) && found[k.id] !== null).map(k => [found[k.id], found[k.id] + k.quote.length, k.id]);
      const a = S.commenting?.topic === el.dataset.topic && S.commenting.anchor, at = a ? Anchors.find(a, text) : null;
      if (at !== null) marks.push([at, at + a.quote.length, "new"]);
      return { el, marks };
    });
    const now = S.current + JSON.stringify(jobs.map(j => j.marks));
    if (now === marked && document.querySelectorAll("mark").length) return;
    if (selection()) { Notes.late = true; return; }   // laufende Markierung nicht zerstören
    marked = now;
    for (const { el, marks } of jobs) { Anchors.clear(el); for (const m of marks) Anchors.mark(el, ...m); }
  }

  const buttons = (k, root) => !Store.canWrite() ? "" : `${root ? `<button type="button" data-do="reply">${T("Antworten")}</button><button type="button" data-do="done">${k.done ? T("Wieder öffnen") : T("Erledigt")}</button>` : ""}${k.who === Team.who && !k.replies?.length ? `<button type="button" data-do="delete">${T("Löschen")}</button>` : ""}`;
  // Kommentare stehen in der Sprache der Oberfläche da. Original und Herkunft der Übersetzung lassen sich aufklappen
  const own = k => k.language || Languages.MAIN, other = k => own(k) !== T.language && k.translated?.status === "done" ? k.translated : null;
  const origin = k => {
    const t = other(k);
    if (!t) return own(k) !== T.language && k.translated?.status === "waiting" ? `<p class="origin">${T("Übersetzung ausstehend")}</p>` : "";
    return `<details class="origin"><summary>${own(k) === "de" ? T("Aus dem Deutschen übersetzt") : T("Aus dem Englischen übersetzt")}</summary><p class="text" lang="${own(k)}">${esc(k.text)}</p>
      <p>${T("Modell {a}, Fassung der Anweisung {b}, {c}", { a: esc(t.model), b: esc(t.prompt), c: esc(when(t.at)) })}</p></details>`;
  };
  const said = k => `${Team.icon(k.who) || "<span></span>"}<div><p class="by"><b>${esc(Team.name(k.who))}</b> <span>${esc(when(k.at))}</span></p><p class="text"${other(k) || own(k) === T.language ? "" : ` lang="${own(k)}"`}>${esc(Notes.text(k))}</p>${origin(k)}`;
  const note = k => `<li class="note${k.done ? " done" : ""}" data-id="${esc(k.id)}">
      ${k.quote ? `<button type="button" class="quote${found[k.id] === null ? " lost" : ""}" data-do="jump">${esc(k.quote)}</button>${found[k.id] === null && !S.editing ? `<p class="gone">${T("Diese Stelle wurde geändert oder gelöscht.")}</p>` : ""}` : ""}
      <div class="said">${said(k)}${buttons(k, true)}</div></div>
      ${k.replies.map(a => `<div class="said reply" data-id="${esc(a.id)}">${said(a)}${buttons(a)}</div></div>`).join("")}</li>`;

  // Kommentarspalte ein- und ausklappen. Der Griff zeigt, wie viele Kommentare in diesem Kapitel offen sind
  function drawFold() {
    const n = openNotes(find(S.current).c), folded = isFolded(), btn = $("notes-fold"); btn.hidden = none();
    const name = folded ? T("Kommentare ausklappen") : T("Kommentare einklappen");
    $("reader").classList.toggle("notes-off", folded);
    btn.setAttribute("aria-expanded", !folded); btn.title = name;
    btn.setAttribute("aria-label", T("{a}, {b} offen", { a: name, b: n }));
    btn.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${folded ? "M4 5h16v11H11l-5 4v-4H4z" : "m9 6 6 6-6 6"}"/></svg>${folded && n ? `<span class="badge">${n}</span>` : ""}`;
  }
  // In der Übersetzung eines Buchs gibt es keine Kommentare: Ihre Stellen gehören zum Original
  const none = () => { const { language } = find(S.current).b; return !!language && language !== Languages.MAIN; };
  const isFolded = () => none() || !(peek || S.commenting || (!closed && (opened || S.editing || openNotes(find(S.current).c))));
  function fold(on) {
    closed = on; opened = !on; peek = false; store.set("notes", on ? "zu" : "auf");
    if (on && S.commenting) S.commenting = null;
    if (on && Store.data.comments[S.active]?.done) S.active = null;
    draw();
  }
  const unfold = () => { if (isFolded()) { peek = true; draw(); } };
  $("notes-fold").addEventListener("click", () => fold(!isFolded()));
  // Zu einem Kommentar springen, auch in ein anderes Kapitel. Erledigte werden dafür aufgeklappt und kurz markiert
  function goNote(topic, id) {
    if (none()) Languages.chosen = Languages.MAIN;
    if (S.view !== "docs" || find(topic)?.c.id !== S.current) { S.goal = { topic, id }; location.hash = topic; return; }
    unfold();
    S.active = id; marked = ""; draw();
    const li = document.querySelector(`li.note[data-id="${CSS.escape(id)}"]`);
    if (!li) return;
    if (li.closest(".tlist > details")) { li.closest(".tlist > details").open = true; align(); }
    const mark = document.querySelector(`mark[data-k="${CSS.escape(id)}"]`);
    (mark && getComputedStyle(document.querySelector(".topic")).display === "grid" ? mark : li).scrollIntoView({ block: "center" });
    li.tabIndex = -1; li.focus({ preventScroll: true });
  }

  // Kommentare neben jedem Topic. Das offene Eingabefeld bleibt stehen, wenn neue Kommentare ankommen
  function draw() {
    drawMarks(); drawFold();
    for (const el of document.querySelectorAll(".thread")) {
      const id = el.dataset.topic, all = threads(id), done = all.filter(k => k.done), e = Store.data.edits[id];
      const place = k => k.quote ? found[k.id] ?? 1e9 : -1;
      const openOnes = all.filter(k => !k.done).sort((a, b) => place(a) - place(b));
      if (!el.firstChild) el.innerHTML = '<div class="hints"></div><div class="tlist"></div><div class="tform"></div>';
      const wasOpen = el.querySelector(".tlist > details")?.open;
      const html = `${openOnes.length ? `<ul class="notes">${openOnes.map(note).join("")}</ul>` : ""}
        ${done.length ? `<details${wasOpen ? " open" : ""}><summary>${T("{a} erledigt", { a: done.length })}</summary><ul class="notes">${done.map(note).join("")}</ul></details>` : ""}
        ${e ? `<p class="edited last">${T("Zuletzt geändert von {a}, {b}", { a: esc(Team.name(e.who)), b: esc(when(e.at)) })}</p>` : ""}`;
      const list = el.children[1];
      if (list.dataset.html !== html) {
        const seen = [...list.querySelectorAll("details.origin[open]")].map(d => d.closest("[data-id]").dataset.id);
        list.innerHTML = html; list.dataset.html = html;
        for (const k of seen) { const d = list.querySelector(`[data-id="${CSS.escape(k)}"] details.origin`); if (d) d.open = true; }
      }
      const form = el.lastChild, c = S.commenting?.topic === id ? S.commenting : null, key = c ? JSON.stringify([c.parent, c.anchor]) : "";
      if (!form.firstChild || form.dataset.key !== key) {
        form.dataset.key = key;
        const to = c?.parent && Store.data.comments[c.parent];
        form.innerHTML = c
          ? `<form>${c.anchor ? `<p class="quote">${esc(c.anchor.quote)}</p>` : ""}<label for="note-${id}">${to ? T("Antwort an {a}", { a: esc(Team.name(to.who)) }) : c.anchor ? T("Kommentar zur Stelle") : T("Kommentar zum Abschnitt")}</label><textarea id="note-${id}" rows="2" maxlength="2000">${esc(drafts[id] || "")}</textarea><button type="submit" class="go">${T("Speichern")}</button><button type="button" data-do="cancel">${T("Abbrechen")}</button></form>`
          : `<button type="button" class="link" data-do="open">${T("Abschnitt kommentieren")}</button>`;
      }
      if (!c) form.firstChild.disabled = !Store.canWrite();
    }
    activate(S.active); align(); Notes.onDraw?.();
  }
  function activate(id) {
    S.active = id;
    for (const m of document.querySelectorAll("mark")) m.classList.toggle("on", m.dataset.k === id);
    for (const n of document.querySelectorAll("li.note")) n.classList.toggle("on", n.dataset.id === id);
  }
  // Am breiten Bildschirm steht jeder Kommentar möglichst auf Höhe seiner Stelle
  function align() {
    const first = document.querySelector(".topic");
    if (!first) return;   // direkt in ein Release eingestiegen, noch kein Kapitel gezeichnet
    const beside = getComputedStyle(first).display === "grid";
    for (const n of document.querySelectorAll(".tlist > .notes > .note, .tform")) {
      n.style.marginTop = "";
      const k = n.matches(".tform") ? (S.commenting?.anchor && S.commenting.topic === n.parentElement.dataset.topic ? "new" : null) : n.dataset.id;
      const m = beside && k && document.querySelector(`mark[data-k="${CSS.escape(k)}"]`);
      if (m) n.style.marginTop = Math.max(0, m.getBoundingClientRect().top - n.getBoundingClientRect().top) + "px";
    }
  }
  addEventListener("resize", align);

  function startComment(c) {
    S.commenting = c; $("mark-btn").hidden = true;
    getSelection().removeAllRanges();
    unfold();
    draw(); $("note-" + c.topic).focus();
  }
  function endComment() { S.commenting = null; Docs.refresh(); }

  // Knopf an der Markierung
  let anchor = null, wait;
  function offer() {
    const range = selection(), btn = $("mark-btn");
    if (!range && Notes.late) { Notes.late = false; Docs.refresh(); }
    anchor = range && !none() && !S.editing && Store.canWrite() ? Anchors.fromRange(range) : null;
    btn.hidden = !anchor;
    if (!anchor) return;
    const box = [...range.getClientRects()].at(-1) || range.getBoundingClientRect();
    btn.style.top = box.bottom + scrollY + 8 + "px";
    btn.style.left = Math.max(12, Math.min(box.right - btn.offsetWidth / 2, innerWidth - btn.offsetWidth - 12)) + "px";
  }
  document.addEventListener("selectionchange", () => { clearTimeout(wait); wait = setTimeout(offer, 200); });
  $("mark-btn").addEventListener("mousedown", e => e.preventDefault());   // Markierung behalten
  $("mark-btn").addEventListener("click", () => { const a = anchor; if (a) startComment({ topic: a.topic, anchor: a }); });
  $("chapter").addEventListener("input", e => { if (e.target.id.startsWith("note-")) drafts[S.commenting.topic] = e.target.value; });
  $("chapter").addEventListener("click", e => {
    const mark = e.target.closest("mark"), what = e.target.dataset.do, topic = e.target.closest(".thread")?.dataset.topic;
    if (mark && mark.dataset.k !== "new" && !selection()) {
      unfold();
      activate(mark.dataset.k);
      document.querySelector("li.note.on")?.scrollIntoView({ block: "nearest" });
      return;
    }
    if (!topic) return;
    const rootId = e.target.closest("li.note")?.dataset.id, id = e.target.closest("[data-id]")?.dataset.id;
    if (rootId) activate(rootId);
    if (rootId && !what && Store.data.comments[rootId]?.done) draw();   // die Stelle eines erledigten Kommentars nur zeigen, wenn man ihn ansieht
    if (what === "jump") document.querySelector("mark.on")?.scrollIntoView({ block: "center" });
    if (what === "open") startComment({ topic });
    if (what === "reply") startComment({ topic, parent: rootId });
    if (what === "cancel") { delete drafts[topic]; endComment(); }
    if (what === "done") Store.put("comments", id, { ...Store.data.comments[id], done: !Store.data.comments[id].done });
    if (what === "done") S.active = null;
    if (what === "delete") Store.put("comments", id, null);
    if (what === "done" || what === "delete") { draw(); Docs.drawBooks(); }
  });
  // „1 erledigt“ wieder zugeklappt: auch die Stelle im Text nicht mehr zeigen
  $("chapter").addEventListener("toggle", e => { if (e.target.matches(".tlist > details") && !e.target.open && Store.data.comments[S.active]?.done) { S.active = null; draw(); } }, true);
  $("chapter").addEventListener("submit", e => {
    e.preventDefault();
    const { topic, anchor: a, parent } = S.commenting, text = (drafts[topic] || "").trim();
    if (!text) return;
    const id = Store.newId();
    Store.put("comments", id, { topic, text, language: T.language, who: Team.who, at: new Date().toISOString(), done: false, ...(parent && { parent }), ...(a && { quote: a.quote, before: a.before, after: a.after, start: a.start }) });
    delete drafts[topic]; S.active = parent || id; opened = true;
    endComment();
    (isFolded() ? $("notes-fold") : document.querySelector(`.thread[data-topic="${topic}"] .link`))?.focus({ preventScroll: true });
  });

  Object.assign(Notes, {
    text: k => other(k)?.text || k.text,          // in der Sprache der Oberfläche, soweit übersetzt
    draw, align, unfold, selection, go: goNote,
    late: false,                                   // ein Neuzeichnen wartet, bis die Markierung aufgehoben ist
    leave: () => { opened = peek = false; },              // anderes Kapitel: Spalte wieder von selbst auf oder zu
    onDraw: null                                   // Schreibhilfe zeichnet danach ihre Hinweise
  });
}

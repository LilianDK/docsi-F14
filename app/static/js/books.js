{
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const store = {
    get(k) { try { return localStorage.getItem("docsi-" + k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem("docsi-" + k, v); } catch {} }
  };

  // Buch von vorn in derselben Pixel-Art wie Tiere und Dackel; Lesezeichen, wenn es offen ist
  const COVER = [".ddcccccccccc.", ...Array(12).fill("dddccccccccccc"), "ddppppppppppp.", "ddplllllllllp.", "ddppppppppppp.", ".ddcccccccccc.", ".............."];
  const EMBLEM = {
    layers: ["..............", "....wwwwwww...", "..............", "....wwwwwww...", "..............", "....wwww......"],
    user: ["......www.....", "......www.....", "......www.....", "..............", ".....wwwww....", "....wwwwwww...", "....wwwwwww..."]
  };
  const RIBBON = ["..........yy..", "..........yy..", "..........yy..", "..........yy..", "..........yy.."];
  const bookIcon = (b, open) => {
    const dark = `color-mix(in srgb, ${b.color} 66%, black)`;
    const pal = { c: b.color, d: dark, p: "var(--book-paper)", l: "var(--book-lines)", w: "var(--book-sign)", y: "var(--book-ribbon)" };
    return `<svg class="pixel" viewBox="0 0 14 18" shape-rendering="crispEdges" aria-hidden="true">${Pixel.rects(COVER, pal)}${Pixel.rects(EMBLEM[b.icon] || [], pal, 3)}${open ? Pixel.rects(RIBBON, pal, 13) : ""}</svg>`;
  };

  let view = "docs", open = null, current = null, section = null, query = "", editing = false;
  let seen = "";              // zuletzt gezeichneter Stand des Kapitels
  let commenting = null;      // offenes Kommentarfeld: { topic, anchor, parent }
  let saveError = "";         // warum das letzte Release nicht entstand
  let created = null;         // gerade erstelltes Release, für die Meldung
  let active = null;          // angeklickter Kommentar
  let goal = null;            // Kommentar, zu dem nach dem Kapitelwechsel gesprungen wird
  let folded = store.get("notes") === "zu";   // Kommentarspalte eingeklappt
  const drafts = {};          // angefangene Kommentare je Topic

  const books = () => Store.books.map(b => Versions.working(b));
  const find = id => {
    for (const b of books()) for (const [i, c] of b.chapters.entries()) {
      if (c.id === id) return { b, i, c };
      if (c.sections?.some(s => s.id === id)) return { b, i, c, sec: id };
    }
  };
  // Nummern ergeben sich aus der Reihenfolge in app/book_template.py: 1, 1.1, 1.2 …
  const num = (b, c, s) => { const n = b.chapters.indexOf(c) + 1; return s ? `${n}.${c.sections.indexOf(s) + 1}` : `${n}`; };
  const label = (b, c, s) => `<span class="num">${num(b, c, s)}</span> <span>${esc((s || c).title)}</span>`;
  const comments = topic => Object.entries(Store.data.comments).filter(([, k]) => k.topic === topic).map(([id, k]) => ({ id, ...k })).sort((a, b) => a.at < b.at ? -1 : 1);
  // Hauptkommentare mit ihren Antworten. Fehlt der Hauptkommentar, steht die Antwort für sich
  const threads = topic => {
    const all = comments(topic), root = k => !all.some(p => p.id === k.parent);
    return all.filter(root).map(k => ({ ...k, replies: all.filter(a => a.parent === k.id) }));
  };
  const badge = c => {
    const n = [c, ...(c.sections || [])].reduce((n, t) => n + threads(t.id).filter(k => !k.done).length, 0);
    return n ? `<span class="badge" title="Offene Kommentare" aria-label="${n} offene Kommentare">${n}</span>` : "";
  };
  const hit = (b, c) => [b.title, c.title, ...c.text.map(p => Links.plain(p)), ...Tables.of(c).flatMap(x => Tables.lines(x)), ...(c.sections || []).flatMap(s => [s.title, ...s.text.map(p => Links.plain(p)), ...Tables.of(s).flatMap(x => Tables.lines(x))])].join(" ").toLowerCase().includes(query);

  // Auf- und zugeklappte Kapitel. Ohne eigene Wahl ist nur das aktuelle offen
  const folds = new Map();
  const unfolded = c => folds.get(c.id) ?? c.id === current;
  const cur = (is, what) => view === "docs" && is ? ` aria-current="${what}"` : "";
  const chapterRow = (b, c) => `<li><div class="row">${c.sections ? `<button type="button" class="fold" id="fold-${c.id}" data-fold="${c.id}" aria-expanded="${unfolded(c)}" aria-label="Unterkapitel von ${esc(c.title)}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg></button>` : ""}
    <a href="#${c.id}"${cur(c.id === current, "page")}>${label(b, c)}${badge(c)}</a></div>${c.sections && unfolded(c) ? `<ul>${c.sections.map(s => `<li><a href="#${s.id}"${cur(s.id === section, "location")}>${label(b, c, s)}</a></li>`).join("")}</ul>` : ""}</li>`;

  function drawBooks() {
    const rows = books().map(b => ({ b, list: query ? b.chapters.filter(c => hit(b, c)) : b.chapters })).filter(r => r.list.length);
    $("books").innerHTML = rows.map(({ b, list }) => {
      const isOpen = !!query || open === b.id;
      const count = query ? `${list.length} Treffer` : `${list.length} Kapitel`;
      return `<li><button class="book" type="button" id="book-${b.id}" data-id="${b.id}" aria-expanded="${isOpen}">${bookIcon(b, isOpen)}<span><b>${esc(b.title)}</b><small>${count}</small></span></button>
        ${isOpen ? `<ul class="chapters" >${query ? "" : `<li><div class="row"><a href="#deckblatt-${b.id}"${view === "cover" && Covers.current === b.id ? ' aria-current="page"' : ""}><span class="num"></span> <span>Deckblatt</span></a></div></li>`}${list.map(c => chapterRow(b, c)).join("")}</ul>` : ""}</li>`;
    }).join("");
    $("none").textContent = !Store.project ? "" : Store.books.length ? "Kein Kapitel gefunden." : "Für Ihr Konto gibt es hier fertige Releases.";
    $("none").hidden = rows.length > 0;
  }

  const type = t => `<p class="type">DITA ${t.type}</p>`;

  const sheet = (t, b) => Tables.html(t, esc, s => Links.html(s, b));

  // Überschrift, beim Bearbeiten als Eingabefeld. Die Nummer kommt immer aus der Reihenfolge; leer = ursprüngliche Überschrift
  const heading = (t, nr) => editing
    ? `<span>${nr}</span><input class="edit-title" id="title-${t.id}" data-topic="${t.id}" aria-label="Überschrift ${nr}" maxlength="120" autocomplete="off" placeholder="${esc(t.base)}" value="${esc(t.title)}">`
    : `<span class="nr">${nr} </span>${esc(t.title)}`;

  // Unter dem Eingabefeld: wohin die Links im Text führen
  const linked = (text, b) => Links.parse(text).filter(p => p.to).map(p => {
    const g = Links.target(b, p.to);
    return `<span class="${g ? "" : "broken"}">${esc(p.t)}${g ? ` führt zu ${esc(g.web ? g.href : `${g.nr} ${g.title}`)}` : ""}</span>`;
  }).join("") || "Verlinken: Text markieren, dann Strg+K. Listen beginnen mit -, **fett** steht in Sternchen";

  // Text eines Topics, beim Bearbeiten als Eingabefeld
  const body = (t, b) => editing
    ? `<p class="edited">${esc(t.hint)}</p><div id="clash-${t.id}">${clash(t, b)}</div><textarea class="edit" id="edit-${t.id}" data-topic="${t.id}" aria-label="Text: ${esc(t.title)}" rows="3">${esc(t.text.join("\n\n"))}</textarea>
      <div class="linking"><button type="button" class="link" data-do="link">Verlinken</button><button type="button" class="link" data-do="table-new">Tabelle hinzufügen</button>${t.insert ? `<button type="button" class="link" data-do="table-insert">${esc(t.insert.label)}</button>` : ""}${Store.level("kern") > 1 ? '<button type="button" class="link" data-do="ai">Mit KI schreiben</button>' : ""}<span id="links-${t.id}">${linked(t.text.join("\n\n"), b)}</span></div>
      <div id="ai-${t.id}">${proposal(t, b)}</div><div class="tables" id="tables-${t.id}">${tables(t, b)}</div>`
    : Tables.flow(t).map(x => x.table ? sheet(x.table, b) : Markdown.html(x.p, b)).join("") || `<p class="text empty">Noch kein Text. ${esc(t.hint)}</p>`;

  // Zwei haben dieselbe Stelle geändert: beide Fassungen zeigen, einer entscheidet
  const clash = (t, b) => {
    const c = Store.clashes[t.id]?.theirs;
    return !c ? "" : `<div class="box warn" role="alert"><p><b>${esc(Team.name(c.who))} hat diesen Abschnitt gleichzeitig geändert.</b> Ihr Text steht unten und ist noch nicht gespeichert. So lautet die andere Fassung:</p>
      <div class="other">${c.title ? `<p><b>${esc(c.title)}</b></p>` : ""}${Tables.flow(Versions.topic({ ...c, id: t.id })).map(x => x.table ? sheet(x.table, b) : Markdown.html(x.p, b)).join("") || "Leer"}</div>
      <p><button type="button" class="link" data-do="mine">Meine Fassung behalten</button><button type="button" class="link" data-do="theirs">Andere Fassung übernehmen</button></p></div>`;
  };
  // Vorschlag der KI: steht unter dem Text, bis ihn jemand übernimmt oder verwirft
  const ideas = {};
  const proposal = (t, b) => {
    const i = ideas[t.id];
    return !i ? "" : i.busy ? '<div class="box"><p role="status">Die KI schreibt. Das kann einige Minuten dauern, Sie können weiterarbeiten.</p></div>'
      : i.error ? `<div class="box warn"><p role="alert">${esc(i.error)}</p><p><button type="button" class="link" data-do="ai">Noch einmal</button><button type="button" class="link" data-do="ai-drop">Schließen</button></p></div>`
      : i.before ? '<div class="box"><p role="status">Der Vorschlag ist übernommen. Bitte prüfen.<button type="button" class="link" data-do="ai-undo">Rückgängig</button><button type="button" class="link" data-do="ai-drop">Schließen</button></p></div>'
      : `<div class="box"><p><b>Vorschlag der KI.</b> Ersetzt den Text oben, vorhandene Tabellen bleiben.${i.truncated ? " Das Projekt ist sehr groß, die KI hat nicht alles gelesen." : ""}${i.cut_off ? " Die Antwort wurde abgeschnitten." : ""}</p>
        <div class="other">${Tables.flow({ text: Markdown.paras(i.text), tables: [...Tables.of(t), ...i.tables] }).filter(x => !(x.n < Tables.of(t).length)).map(x => x.table ? sheet(x.table, b) : Markdown.html(x.p, b)).join("")}</div>
        <p><button type="button" class="link" data-do="ai-take">Übernehmen</button><button type="button" class="link" data-do="ai-drop">Verwerfen</button></p></div>`;
  };
  // Nur neu zeichnen, wenn sich etwas geändert hat, sonst springen Fokus und Markierung
  const boxes = (t, b) => { for (const [name, html] of [["clash", clash(t, b)], ["ai", proposal(t, b)]]) { const el = $(`${name}-${t.id}`); if (el && el.dataset.html !== html) el.innerHTML = el.dataset.html = html; } };
  const topicOf = id => { const f = find(id); return f && { b: f.b, t: f.sec ? f.c.sections.find(s => s.id === f.sec) : f.c }; };
  async function think(id, what) {
    const { t, b } = topicOf(id), show = () => { const f = topicOf(id); if (f && $("ai-" + id)) boxes(f.t, f.b); }, i = ideas[id];
    const save = v => { Store.put("edits", id, { ...Store.data.edits[id], ...v, who: Team.who, at: new Date().toISOString() }); drawChapter(); drawVersion(); };
    if (what === "ai") {
      ideas[id] = { busy: true }; show();
      try { await Store.flush(); const r = await Api.json("POST", Store.url(`/topics/${id}/draft`)); ideas[id] = { ...r, tables: r.tables.map(x => Tables.norm(x)) }; } catch (e) { ideas[id] = { error: e.text }; }
      return show();
    }
    delete ideas[id];
    if (what === "ai-take") { ideas[id] = { before: { text: Store.data.edits[id]?.text || "", tables: Tables.of(t) } }; return save({ text: i.text, tables: [...Tables.of(t), ...i.tables] }); }
    if (what === "ai-undo") return save(i.before);
    show(); $("edit-" + id)?.focus({ preventScroll: true });
  }
  // Beim Bearbeiten stehen die Tabellen nummeriert unter dem Textfeld
  const tables = (t, b) => Tables.of(t).map((x, n) => `<div data-n="${n}"><p class="linking"><b>Tabelle ${n + 1}</b><button type="button" class="link" data-do="table-edit">Bearbeiten</button><button type="button" class="link" data-do="table-drop">Entfernen</button></p>${sheet(x, b)}</div>`).join("")
    + (Tables.of(t).length ? '<p class="edited">Tabellen stehen am Ende des Abschnitts. Schreiben Sie [Tabelle 1] in einen eigenen Absatz, um die erste an diese Stelle zu setzen.</p>' : "");
  function changeTable(id, n, what) {
    const now = () => find(id), topic = f => f.sec ? f.c.sections.find(s => s.id === f.sec) : f.c, list = () => Tables.of(topic(now()));
    const save = all => {
      Store.put("edits", id, { ...Store.data.edits[id], tables: all, who: Team.who, at: new Date().toISOString() });
      const at = $("tables-" + id);
      if (at) at.innerHTML = at.dataset.html = tables({ tables: all }, now().b);
      drawVersion(); drawThreads();
    };
    if (what === "drop") return save(list().filter((_, i) => i !== n));
    const before = JSON.stringify(list()[n]);
    Tables.edit(what === "insert" ? Tables.norm(topic(now()).insert.table) : n === undefined ? Tables.empty() : list()[n], t => {
      const all = list();
      // Hat inzwischen jemand anderes diese Tabelle geändert, bleiben beide erhalten
      if (n === undefined || JSON.stringify(all[n]) !== before) save([...all, t]); else save(all.with(n, t));
      document.querySelector(`#tables-${CSS.escape(id)} [data-n="${n ?? all.length}"] button`)?.focus();
    });
  }
  const thread = t => `<div class="thread" data-topic="${t.id}"></div>`;

  const when = at => new Date(at).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" });

  // Leiste über dem Text: Stand der Working Version, fragen, bearbeiten, Release erstellen
  function drawVersion() {
    const { b } = find(current), can = Store.canEdit(b.id), last = Versions.releases(b.id).at(-1), changed = Versions.changed(b), bad = Links.broken(b);
    const why = saveError ? `<span class="bad" role="alert">${esc(saveError)}</span>` : "";
    const since = !last ? "Noch kein Release" : `${changed ? "Geändert seit" : "Unverändert seit"} <a href="#release-${esc(last.id)}">Release ${esc(last.n)}</a>`;
    $("version").innerHTML = `<div class="vrow"><p class="vinfo" role="status"><b>Working Version</b> ${created ? `<a href="#release-${created.id}">Release ${created.n}</a> ist erstellt.` : why || `${since}. ${can || Store.error ? esc(Store.status()) : ""}`}</p>
        <button class="ask-open" type="button">Buch fragen</button>
        ${Store.level(b.id) > 2 ? `<button id="edit" type="button"${can ? "" : " disabled"}>${editing ? "Fertig" : "Bearbeiten"}</button>
        <button id="freeze" type="button"${can && changed ? "" : " disabled"}>Release erstellen</button>` : ""}</div>
      <form id="freeze-form" class="vrow" hidden><label for="freeze-note">Was ist neu? (optional)</label>
        <input id="freeze-note" maxlength="200" autocomplete="off">
        <button type="submit" class="go">Release ${(last?.n || 0) + 1} einfrieren</button><button id="freeze-cancel" type="button">Abbrechen</button>${bad.length ? `<p class="bad">${bad.length === 1 ? "Ein Link ist" : `${bad.length} Links sind`} defekt: ${bad.map(l => `<a href="#${esc(l.id)}">„${esc(l.t)}“ in ${esc(l.nr)} ${esc(l.title)}</a>`).join(", ")}</p>` : ""}</form>`;
  }

  // Markierter Text in der Seite, solange die Maus oder der Finger ihn hält
  const selection = () => {
    const sel = getSelection();
    return sel.rangeCount && !sel.isCollapsed && $("chapter").contains(sel.anchorNode) ? sel.getRangeAt(0) : null;
  };

  // Hervorhebungen im Text setzen. found: Kommentar-id -> Position oder null, wenn die Stelle nicht mehr da ist
  const found = {};
  let marked = "", late = false;
  function drawMarks() {
    if (editing) { marked = ""; return; }
    const jobs = [...document.querySelectorAll(".topic")].map(el => {
      const { text } = Anchors.read(el);
      const list = threads(el.dataset.topic).filter(k => k.quote);
      for (const k of list) found[k.id] = Anchors.find(k, text);
      const marks = list.filter(k => (!k.done || k.id === active) && found[k.id] !== null).map(k => [found[k.id], found[k.id] + k.quote.length, k.id]);
      const a = commenting?.topic === el.dataset.topic && commenting.anchor, at = a ? Anchors.find(a, text) : null;
      if (at !== null) marks.push([at, at + a.quote.length, "new"]);
      return { el, marks };
    });
    const now = current + JSON.stringify(jobs.map(j => j.marks));
    if (now === marked && document.querySelectorAll("mark").length) return;
    if (selection()) { late = true; return; }   // laufende Markierung nicht zerstören
    marked = now;
    for (const { el, marks } of jobs) { Anchors.clear(el); for (const m of marks) Anchors.mark(el, ...m); }
  }

  const buttons = (k, root) => !Store.canWrite() ? "" : `${root ? `<button type="button" data-do="reply">Antworten</button><button type="button" data-do="done">${k.done ? "Wieder öffnen" : "Erledigt"}</button>` : ""}${k.who === Team.who && !k.replies?.length ? '<button type="button" data-do="delete">Löschen</button>' : ""}`;
  const said = k => `${Team.icon(k.who)}<div><p class="by"><b>${esc(Team.name(k.who))}</b> <span>${esc(when(k.at))}</span></p><p class="text">${esc(k.text)}</p>`;
  const note = k => `<li class="note${k.done ? " done" : ""}" data-id="${esc(k.id)}">
      ${k.quote ? `<button type="button" class="quote${found[k.id] === null ? " lost" : ""}" data-do="jump">${esc(k.quote)}</button>${found[k.id] === null && !editing ? '<p class="gone">Diese Stelle wurde geändert oder gelöscht.</p>' : ""}` : ""}
      <div class="said">${said(k)}${buttons(k, true)}</div></div>
      ${k.replies.map(a => `<div class="said reply" data-id="${esc(a.id)}">${said(a)}${buttons(a)}</div></div>`).join("")}</li>`;

  // Kommentarspalte ein- und ausklappen. Der Griff zeigt, wie viele Kommentare in diesem Kapitel offen sind
  function drawFold() {
    const { c } = find(current), n = [c, ...(c.sections || [])].reduce((n, t) => n + threads(t.id).filter(k => !k.done).length, 0), btn = $("notes-fold");
    const name = `Kommentare ${folded ? "ausklappen" : "einklappen"}`;
    $("reader").classList.toggle("notes-off", folded);
    btn.setAttribute("aria-expanded", !folded); btn.title = name;
    btn.setAttribute("aria-label", `${name}, ${n} offen`);
    btn.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${folded ? "m15 6-6 6 6 6" : "m9 6 6 6-6 6"}"/></svg><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H11l-5 4v-4H4z"/></svg>${n ? `<span class="badge">${n}</span>` : ""}`;
  }
  function fold(on) { folded = on; store.set("notes", on ? "zu" : "auf"); drawFold(); align(); }
  $("notes-fold").addEventListener("click", () => fold(!folded));
  // Zu einem Kommentar springen, auch in ein anderes Kapitel. Erledigte werden dafür aufgeklappt und kurz markiert
  function goNote(topic, id) {
    if (view !== "docs" || find(topic)?.c.id !== current) { goal = { topic, id }; location.hash = topic; return; }
    if (folded) fold(false);
    active = id; marked = ""; drawThreads();
    const li = document.querySelector(`li.note[data-id="${CSS.escape(id)}"]`);
    if (!li) return;
    if (li.closest("details")) { li.closest("details").open = true; align(); }
    const mark = document.querySelector(`mark[data-k="${CSS.escape(id)}"]`);
    (mark && getComputedStyle(document.querySelector(".topic")).display === "grid" ? mark : li).scrollIntoView({ block: "center" });
    li.tabIndex = -1; li.focus({ preventScroll: true });
  }

  // Kommentare neben jedem Topic. Das offene Eingabefeld bleibt stehen, wenn neue Kommentare ankommen
  function drawThreads() {
    drawMarks(); drawFold();
    for (const el of document.querySelectorAll(".thread")) {
      const id = el.dataset.topic, all = threads(id), done = all.filter(k => k.done), e = Store.data.edits[id];
      const place = k => k.quote ? found[k.id] ?? 1e9 : -1;
      const openOnes = all.filter(k => !k.done).sort((a, b) => place(a) - place(b));
      if (!el.firstChild) el.innerHTML = '<div class="tlist"></div><div class="tform"></div>';
      const wasOpen = el.querySelector("details")?.open;
      const html = `${openOnes.length ? `<ul class="notes">${openOnes.map(note).join("")}</ul>` : ""}
        ${done.length ? `<details${wasOpen ? " open" : ""}><summary>${done.length} erledigt</summary><ul class="notes">${done.map(note).join("")}</ul></details>` : ""}
        ${e ? `<p class="edited">Zuletzt geändert von ${esc(Team.name(e.who))}, ${esc(when(e.at))}</p>` : ""}`;
      const list = el.firstChild;
      if (list.dataset.html !== html) { list.innerHTML = html; list.dataset.html = html; }
      const form = el.lastChild, c = commenting?.topic === id ? commenting : null, key = c ? JSON.stringify([c.parent, c.anchor]) : "";
      if (!form.firstChild || form.dataset.key !== key) {
        form.dataset.key = key;
        const to = c?.parent && Store.data.comments[c.parent];
        form.innerHTML = c
          ? `<form>${c.anchor ? `<p class="quote">${esc(c.anchor.quote)}</p>` : ""}<label for="note-${id}">${to ? `Antwort an ${esc(Team.name(to.who))}` : c.anchor ? "Kommentar zur Stelle" : "Kommentar zum Abschnitt"}</label><textarea id="note-${id}" rows="2" maxlength="2000">${esc(drafts[id] || "")}</textarea><button type="submit" class="go">Speichern</button><button type="button" data-do="cancel">Abbrechen</button></form>`
          : '<button type="button" class="link" data-do="open">Abschnitt kommentieren</button>';
      }
      if (!c) form.firstChild.disabled = !Store.canWrite();
    }
    activate(active); align();
  }
  function activate(id) {
    active = id;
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
      const k = n.matches(".tform") ? (commenting?.anchor && commenting.topic === n.parentElement.dataset.topic ? "new" : null) : n.dataset.id;
      const m = beside && k && document.querySelector(`mark[data-k="${CSS.escape(k)}"]`);
      if (m) n.style.marginTop = Math.max(0, m.getBoundingClientRect().top - n.getBoundingClientRect().top) + "px";
    }
  }
  addEventListener("resize", align);

  function startComment(c) {
    commenting = c; $("mark-btn").hidden = true;
    getSelection().removeAllRanges();
    if (folded) fold(false);
    drawThreads(); $("note-" + c.topic).focus();
  }
  function endComment() { commenting = null; refresh(); }

  // Knopf an der Markierung
  let anchor = null, wait;
  function offer() {
    const range = selection(), btn = $("mark-btn");
    if (!range && late) { late = false; refresh(); }
    anchor = range && !editing && Store.canWrite() ? Anchors.fromRange(range) : null;
    btn.hidden = !anchor;
    if (!anchor) return;
    const box = [...range.getClientRects()].at(-1) || range.getBoundingClientRect();
    btn.style.top = box.bottom + scrollY + 8 + "px";
    btn.style.left = Math.max(12, Math.min(box.right - btn.offsetWidth / 2, innerWidth - btn.offsetWidth - 12)) + "px";
  }
  document.addEventListener("selectionchange", () => { clearTimeout(wait); wait = setTimeout(offer, 200); });
  $("mark-btn").addEventListener("mousedown", e => e.preventDefault());   // Markierung behalten
  $("mark-btn").addEventListener("click", () => { const a = anchor; if (a) startComment({ topic: a.topic, anchor: a }); });

  // Was man vom Kapitel sieht. rev und Zeitpunkt gehören nicht dazu, sonst würde nach jedem Speichern neu gezeichnet
  const look = (b, c) => b.title + JSON.stringify(c, (k, v) => k === "edit" ? undefined : v);
  function drawChapter() {
    const { b, i, c } = find(current);
    seen = look(b, c);
    const prev = b.chapters[i - 1], next = b.chapters[i + 1];
    $("chapter").innerHTML = `<p class="from">${bookIcon(b)}<span>${esc(b.title)}</span></p>
      <section class="topic" data-topic="${c.id}"><div class="content"><h1 id="title" tabindex="-1">${heading(c, num(b, c))}</h1>
      ${c.sections ? "" : type(c)}
      ${body(c, b)}</div>${thread(c)}</section>
      ${(c.sections || []).map(s => `<section class="topic" data-topic="${s.id}"><div class="content"><h2 id="${s.id}" tabindex="-1">${heading(s, num(b, c, s))}</h2>${type(s)}${body(s, b)}</div>${thread(s)}</section>`).join("")}
      <nav class="pager" aria-label="Blättern">
        ${prev ? `<a href="#${prev.id}"><small>Voriges Kapitel</small>${num(b, prev)} ${esc(prev.title)}</a>` : ""}
        ${next ? `<a class="next" href="#${next.id}"><small>Nächstes Kapitel</small>${num(b, next)} ${esc(next.title)}</a>` : ""}</nav>`;
    drawThreads();
  }

  // Kapitel zeigen; gibt es das nicht, zuletzt gelesenes oder erstes Kapitel
  function show(id, jump) {
    const release = Releases.parse(id);
    Covers.current = Covers.parse(id);
    if (!books().some(b => b.id === Covers.current)) Covers.current = null;
    const { admin } = Store.me, pages = { projekte: "projects", konto: "account", ...(admin && { zugriff: "access", user: "users" }) };
    view = Covers.current ? "cover" : pages[id] || (id === "releases" ? "releases" : release ? "release" : Store.books.length ? "docs" : Store.project ? "releases" : "projects");
    for (const v of ["docs", "cover", "users", "releases", "release", "projects", "access", "account"]) $(v).hidden = v !== view;
    $("nav-docs").hidden = $("search").hidden = !Store.books.length; $("nav-releases").hidden = !Store.project; $("nav-user").hidden = !admin || !Store.project;
    for (const [nav, on] of [["nav-project", view === "projects" || view === "access"], ["nav-account", view === "account"], ["nav-docs", view === "docs" || view === "cover"], ["nav-releases", view.startsWith("release")], ["nav-user", view === "users"]]) $(nav).toggleAttribute("aria-current", on);
    $("mark-btn").hidden = true;
    if (view !== "docs") {
      const same = view === "release" && Releases.current === release.id;
      Releases.current = release?.id || null;
      ({ projects: Projects, access: Access, account: Account })[view]?.show();
      if (view === "releases") Releases.drawList();
      if (view === "release" && (!same || !$("release-title"))) Releases.draw();
      if (view === "cover") { open = Covers.current; Covers.draw(); }
      drawBooks(); Docs.onShow?.();
      const goal = release?.topic && $("r-" + release.topic);
      if (goal) { goal.focus({ preventScroll: true }); goal.scrollIntoView(); }
      else if (jump) scrollTo(0, 0);
      return;
    }
    Releases.current = null;
    const f = find(id) || find(store.get("last")) || find(books()[0].chapters[0].id);
    if (f.c.id !== current) folds.delete(f.c.id);
    current = f.c.id; section = f.sec || null; open = f.b.id;
    $("nav-docs").href = "#" + current;
    store.set("last", current);
    editing = false; created = null; saveError = ""; commenting = null; active = null; $("mark-btn").hidden = true;
    drawBooks(); drawChapter(); drawVersion(); Docs.onShow?.();
    Docs.onChapter?.(f.b.id);
    if (goal) { const g = goal; goal = null; return goNote(g.topic, g.id); }
    if (section) { $(section).focus({ preventScroll: true }); $(section).scrollIntoView(); }
    else if (jump) {
      $("title").focus({ preventScroll: true });
      if (matchMedia("(max-width: 640px)").matches) $("reader").scrollIntoView(); else scrollTo(0, 0);
    }
  }

  $("search").addEventListener("input", e => { query = e.target.value.trim().toLowerCase(); drawBooks(); });
  $("books").addEventListener("click", e => {
    const fold = e.target.closest(".fold")?.dataset.fold, here = e.target.closest('.row a[aria-current="page"]');
    // Pfeil oder das schon offene Kapitel noch einmal anklicken: auf- oder zuklappen
    if (fold || (here && !section)) {
      const id = fold || current;
      e.preventDefault();
      folds.set(id, !(folds.get(id) ?? id === current));
      drawBooks(); (fold ? $("fold-" + id) : document.querySelector('.row a[aria-current="page"]')).focus();
      return;
    }
    const btn = e.target.closest(".book");
    if (!btn || query) return;
    const id = btn.dataset.id;
    open = open === id ? null : id;
    drawBooks(); $(btn.id).focus();
  });
  $("version").addEventListener("click", e => {
    if (e.target.id === "edit") {
        editing = !editing; created = null; saveError = "";
        drawBooks(); drawChapter(); drawVersion();
        (editing ? document.querySelector(".edit-title") : $("edit")).focus({ preventScroll: true });
    }
    if (e.target.id === "freeze") { $("freeze-form").hidden = false; $("freeze-note").focus(); };
    if (e.target.id === "freeze-cancel") { $("freeze-form").hidden = true; $("freeze").focus(); }
  });
  let freezing = false;
  $("version").addEventListener("submit", async e => {
    e.preventDefault();
    if (freezing) return;
    const b = find(current).b, was = current;
    freezing = true; editing = false; created = null; saveError = "";
    const work = Versions.freeze(b, $("freeze-note").value.trim()).catch(e => { saveError = `Kein Release erstellt. ${e.text}`; });
    drawBooks(); drawChapter(); drawVersion(); $("freeze").disabled = true;
    const made = await work;
    freezing = false;
    if (view !== "docs" || current !== was) return;
    if (!made) return drawVersion();
    created = made;
    if (editing) return drawVersion();   // inzwischen schon weitergearbeitet
    editing = false;
    drawBooks(); drawChapter(); drawVersion();
    document.querySelector(".vinfo a").focus();
  });
  $("chapter").addEventListener("input", e => {
    if (e.target.id.startsWith("note-")) { drafts[commenting.topic] = e.target.value; return; }
    const id = e.target.dataset.topic;
    if (!id) return;
    Store.put("edits", id, { ...Store.data.edits[id], [e.target.matches(".edit-title") ? "title" : "text"]: e.target.value, who: Team.who, at: new Date().toISOString() }, 600);
    if (e.target.matches(".edit-title")) drawBooks();
    else $("links-" + id).innerHTML = linked(e.target.value, find(current).b);
    if ($("freeze-form").hidden) drawVersion();
    drawThreads();
  });
  $("chapter").addEventListener("click", e => {
    const mark = e.target.closest("mark"), what = e.target.dataset.do, topic = e.target.closest(".thread")?.dataset.topic;
    if (mark && mark.dataset.k !== "new" && !selection()) {
      if (folded) fold(false);
      activate(mark.dataset.k);
      document.querySelector("li.note.on")?.scrollIntoView({ block: "nearest" });
      return;
    }
    const rootId = e.target.closest("li.note")?.dataset.id;
    if (rootId) activate(rootId);
    if (!what) return;
    if (what === "link") return Links.open($("edit-" + e.target.closest("[data-topic]").dataset.topic), find(current).b);
    if (what.startsWith("ai")) return think(e.target.closest(".topic").dataset.topic, what);
    if (what === "mine" || what === "theirs") { const id = e.target.closest(".topic").dataset.topic; Store.decide(id, what === "mine"); drawChapter(); drawVersion(); return $("edit-" + id).focus({ preventScroll: true }); }
    if (what.startsWith("table-")) {
      const n = e.target.closest("[data-n]")?.dataset.n;
      return changeTable(e.target.closest(".topic").dataset.topic, n === undefined ? undefined : +n, what.slice(6));
    }
    if (what === "jump") document.querySelector("mark.on")?.scrollIntoView({ block: "center" });
    if (what === "open") startComment({ topic });
    if (what === "reply") startComment({ topic, parent: rootId });
    if (what === "cancel") { delete drafts[topic]; endComment(); }
    const id = e.target.closest("[data-id]")?.dataset.id;
    if (what === "done") Store.put("comments", id, { ...Store.data.comments[id], done: !Store.data.comments[id].done });
    if (what === "delete") Store.put("comments", id, null);
    if (what === "done" || what === "delete") { drawThreads(); drawBooks(); }
  });
  $("chapter").addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && e.target.matches("textarea.edit")) { e.preventDefault(); Links.open(e.target, find(current).b); }
  });
  $("chapter").addEventListener("submit", e => {
    e.preventDefault();
    const { topic, anchor: a, parent } = commenting, text = (drafts[topic] || "").trim();
    if (!text) return;
    const id = Store.newId();
    Store.put("comments", id, { topic, text, who: Team.who, at: new Date().toISOString(), done: false, ...(parent && { parent }), ...(a && { quote: a.quote, before: a.before, after: a.after, start: a.start }) });
    delete drafts[topic]; active = parent || id;
    endComment();
    document.querySelector(`.thread[data-topic="${topic}"] .link`)?.focus({ preventScroll: true });
  });
  // Neues von anderen oder vom Speicher: nur das austauschen, woran hier gerade niemand schreibt
  function refresh() {
    if (!Store.me) return;
    $("nav-project").firstChild.textContent = Store.project?.name || "Projekte";
    if (view === "projects") Projects.draw();
    if (view === "releases") Releases.drawList();
    if (view === "release" && !$("release-title")) show(location.hash.slice(1));   // Speicher hat erst jetzt geantwortet
    if (view === "cover") { if (books().some(b => b.id === Covers.current)) Covers.draw(); else show(null); }
    if (!current || view !== "docs") return drawBooks();
    const focus = document.activeElement?.id, f = find(current);
    if (!f) return show(null);
    drawBooks();
    if (editing) {
      for (const el of document.querySelectorAll(".edit")) {
        const t = [f.c, ...(f.c.sections || [])].find(t => t.id === el.dataset.topic), text = t.text.join("\n\n");
        if (el !== document.activeElement && Markdown.paras(el.value).join("\n\n") !== text) { el.value = text; $("links-" + t.id).innerHTML = linked(text, f.b); }
        boxes(t, f.b);
        const html = tables(t, f.b), at = $("tables-" + t.id);
        if (at.dataset.html !== html) { at.innerHTML = html; at.dataset.html = html; }
      }
      for (const el of document.querySelectorAll(".edit-title")) {
        const t = [f.c, ...(f.c.sections || [])].find(t => t.id === el.dataset.topic);
        if (el !== document.activeElement && (el.value.trim() || t.base) !== t.title) el.value = t.title;
      }
      drawThreads();
    } else {
      const fresh = look(f.b, f.c) === seen;
      if (!fresh && selection()) late = true;
      if (fresh || commenting || late) drawThreads(); else drawChapter();
    }
    if ($("freeze-form").hidden) drawVersion();
    if (focus && document.activeElement?.id !== focus) $(focus)?.focus({ preventScroll: true });
  }
  Store.listeners.push(refresh);
  // Schrift und Daten kommen nach dem ersten Zeichnen und verschieben den Text. Bis jemand selbst etwas tut, beim Ziel bleiben
  let settled = false;
  for (const e of ["wheel", "touchstart", "pointerdown", "keydown"]) addEventListener(e, () => { settled = true; }, { once: true, passive: true });
  const settle = () => { const goal = view === "docs" ? section : view === "release" && /^release-[0-9a-f]+-(.+)$/.exec(location.hash.slice(1))?.[1]; if (goal && !settled) $(view === "docs" ? goal : "r-" + goal)?.scrollIntoView(); };
  Store.listeners.push(settle);
  document.fonts?.ready.then(settle);
  addEventListener("hashchange", () => Store.me && show(location.hash.slice(1), true));

  // Für Releases und Chat. book() ist immer genau das eine offene Buch oder Release
  window.Docs = {
    esc, when, sheet, bookIcon, books, onShow: null, refresh,
    book: () => view === "release" ? Versions.book(Releases.current) : view === "docs" && current ? find(current).b : null,
    realign: align, threads, goNote, onChapter: null,
    // Abschnitte des offenen Buchs mit Nummer und Überschrift
    topics: () => { const { b } = find(current); return b.chapters.flatMap(c => [c, ...(c.sections || [])].map(t => ({ id: t.id, nr: num(b, c, t === c ? null : t), title: t.title }))); },
    start() { refresh(); show(location.hash.slice(1)); }
  };
}

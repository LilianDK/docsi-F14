/* Das Kapitel in der Mitte: lesen und bearbeiten, Tabellen, Vorschläge der KI und die Kopfzeile darüber */
const Chapter = {};
{
  const { $, esc, bookIcon, when, find, num } = Book;
  let slow;                   // Diagramme erst nach einer Pause beim Tippen neu zeichnen
  let seen = "";              // zuletzt gezeichneter Stand des Kapitels

  // Typ und letzte Änderung stören beim Lesen: Den Typ gibt es beim Bearbeiten, beides beim Zeigen auf die Überschrift
  const type = t => S.editing ? `<p class="type">${T("DITA {a}", { a: t.type })}</p>` : "";
  const about = t => { const e = Store.data.edits[t.id]; return S.editing ? "" : ` title="${esc(`DITA ${t.type}${e ? T(", zuletzt geändert von {a}, {b}", { a: Team.name(e.who), b: when(e.at) }) : ""}`)}"`; };

  // nr: Nummer im Buch, fehlt bei allem, was noch nicht darin steht
  const sheet = (t, b, nr) => Tables.html(t, esc, s => Links.html(s, b), Tables.label(t, nr));
  // Text und Tabellen eines Abschnitts zum Lesen, in Working Version und Release
  const reading = (t, b) => { const own = Abbr.once(b); return Tables.flow(t).map(x => x.table ? sheet(x.table, b, Tables.number(b, t.id, x.n)) : Markdown.html(x.p, own)).join("") + Sbom.source(t, b); };

  // Überschrift, beim Bearbeiten als Eingabefeld. Die Nummer kommt immer aus der Reihenfolge; leer = ursprüngliche Überschrift
  const heading = (t, nr) => S.editing
    ? `<span>${nr}</span><input class="edit-title"${T.doc} id="title-${t.id}" data-topic="${t.id}" aria-label="${T("Überschrift {a}", { a: nr })}" maxlength="120" autocomplete="off" placeholder="${esc(t.base)}" value="${esc(t.title)}">`
    : `<span class="nr">${nr} </span>${esc(t.title)}`;

  // Unter dem Eingabefeld: wohin die Links im Text führen
  const linked = (text, b) => Links.parse(text).filter(p => p.to).map(p => {
    const g = Links.target(b, p.to);
    return `<span class="${g ? "" : "broken"}">${esc(p.t)}${g ? ` ${T("führt zu")} ${esc(g.web ? g.href : `${g.nr} ${g.title}`)}` : ""}</span>`;
  }).join("") || "";

  // Text eines Topics, beim Bearbeiten als Eingabefeld
  const body = (t, b) => S.editing
    ? `${Drafts.html(t)}<p class="edited">${esc(t.hint)}</p><div id="clash-${t.id}">${clash(t, b)}</div><div class="writing"><div class="edit"${T.doc} id="edit-${t.id}" data-topic="${t.id}" aria-label="${T("Text: {a}", { a: esc(t.title) })}" aria-describedby="edit-keys"></div><div class="bars" id="bars-${t.id}"></div></div>
      <div class="linking"><button type="button" class="link" data-do="format" aria-haspopup="true">${T("Formatieren")}</button><button type="button" class="link" data-do="link">${T("Verlinken")}</button><button type="button" class="link" data-do="table-new">${T("Tabelle hinzufügen")}</button><button type="button" class="link" data-do="picture-new">${T("Bild hinzufügen")}</button><button type="button" class="link" data-do="figure-new">${T("Diagramm hinzufügen")}</button>${t.insert ? `<button type="button" class="link" data-do="table-insert">${esc(T(t.insert.label))}</button>` : ""}${Store.level("kern") > 1 ? `<button type="button" class="link" data-do="ai">${T("Mit KI schreiben")}</button>` : ""}<button type="button" class="link" data-do="terms">${T("Wortliste")}</button><span id="links-${t.id}">${linked(t.text.join("\n\n"), b)}</span></div>
      <div id="ai-${t.id}">${proposal(t, b)}</div><div class="tables" id="tables-${t.id}">${tables(t, b)}</div><div class="tables" id="figures-${t.id}">${figures(t, b)}</div>`
    : (foreign(b) ? "" : Drafts.html(t)) + reading(t, b) || `<p class="text empty">${T("Noch kein Text. {a}", { a: esc(t.hint) })}</p>`;

  // Zwei haben dieselbe Stelle geändert: beide Fassungen zeigen, einer entscheidet
  const clash = (t, b) => {
    const c = Store.clashes[t.id]?.theirs;
    return !c ? "" : `<div class="box warn" role="alert"><p><b>${T("{a} hat diesen Abschnitt gleichzeitig geändert.", { a: esc(Team.name(c.who)) })}</b> ${T("Ihr Text steht unten und ist noch nicht gespeichert. So lautet die andere Fassung:")}</p>
      <div class="other">${c.title ? `<p><b>${esc(c.title)}</b></p>` : ""}${Tables.flow(Versions.topic({ ...c, id: t.id })).map(x => x.table ? sheet(x.table, b) : Markdown.html(x.p, b)).join("") || T("Leer")}</div>
      <p><button type="button" class="link" data-do="mine">${T("Meine Fassung behalten")}</button><button type="button" class="link" data-do="theirs">${T("Andere Fassung übernehmen")}</button></p></div>`;
  };
  // Vorschlag der KI: steht unter dem Text, bis ihn jemand übernimmt oder verwirft
  const ideas = {};
  const proposal = (t, b) => {
    const i = ideas[t.id];
    return !i ? "" : i.busy ? `<div class="box"><p role="status">${T("Die KI schreibt. Das kann einige Minuten dauern, Sie können weiterarbeiten.")}</p></div>`
      : i.error ? `<div class="box warn"><p role="alert">${esc(i.error)}</p><p><button type="button" class="link" data-do="ai">${T("Noch einmal")}</button><button type="button" class="link" data-do="ai-drop">${T("Schließen")}</button></p></div>`
      : i.before ? `<div class="box"><p role="status">${T("Der Vorschlag ist übernommen. Bitte prüfen.")}<button type="button" class="link" data-do="ai-undo">${T("Rückgängig")}</button><button type="button" class="link" data-do="ai-drop">${T("Schließen")}</button></p></div>`
      : `<div class="box"><p><b>${T("Vorschlag der KI.")}</b> ${T("Ersetzt den Text oben, vorhandene Tabellen bleiben.")}${i.truncated ? " " + T("Das Projekt ist sehr groß, die KI hat nicht alles gelesen.") : ""}${i.cut_off ? " " + T("Die Antwort wurde abgeschnitten.") : ""}</p>
        <div class="other">${Tables.flow({ text: Markdown.paras(i.text), tables: [...Tables.of(t), ...i.tables] }).filter(x => !(x.n < Tables.of(t).length)).map(x => x.table ? sheet(x.table, b) : Markdown.html(x.p, b)).join("")}</div>
        <p><button type="button" class="link" data-do="ai-take">${T("Übernehmen")}</button><button type="button" class="link" data-do="ai-drop">${T("Verwerfen")}</button></p></div>`;
  };
  // Nur neu zeichnen, wenn sich etwas geändert hat, sonst springen Fokus und Markierung
  const boxes = (t, b) => { for (const [name, html] of [["clash", clash(t, b)], ["ai", proposal(t, b)]]) { const el = $(`${name}-${t.id}`); if (el && el.dataset.html !== html) el.innerHTML = el.dataset.html = html; } };
  async function think(id, what) {
    const { t } = Book.topic(id), show = () => { const f = Book.topic(id); if (f && $("ai-" + id)) boxes(f.t, f.b); }, i = ideas[id];
    const save = v => { Store.put("edits", id, { ...Store.data.edits[id], ...v, who: Team.who, at: new Date().toISOString() }); draw(); drawVersion(); };
    if (what === "ai") {
      ideas[id] = { busy: true }; show();
      try { await Store.flush(); const r = await Api.json("POST", Store.url(`/topics/${id}/draft`)); ideas[id] = { ...r, tables: r.tables.map(x => Tables.norm(x)) }; } catch (e) { ideas[id] = { error: e.text }; }
      return show();
    }
    delete ideas[id];
    if (what === "ai-take") { ideas[id] = { before: { text: Store.data.edits[id]?.text || "", tables: byHand(t) } }; return save({ text: i.text, tables: [...byHand(t), ...i.tables.map(x => x.caption.trim() ? x : { ...x, caption: t.title })] }); }
    if (what === "ai-undo") return save(i.before);
    show(); Editor.focus($("edit-" + id));
  }
  // Beim Bearbeiten stehen die Tabellen nummeriert unter dem Textfeld
  const byHand = t => Tables.of(t).filter(x => !x.auto);
  const tables = (t, b) => byHand(t).map((x, n) => `<div data-n="${n}"><p class="linking"><b>${T("Tabelle {a}", { a: Tables.number(b, t.id, n) })}</b><span>${T("Platzhalter im Text: [Tabelle {a}]", { a: n + 1 })}</span><button type="button" class="link" data-do="table-edit">${T("Bearbeiten")}</button><button type="button" class="link" data-do="table-drop">${T("Entfernen")}</button></p>${sheet(x, b, Tables.number(b, t.id, n))}</div>`).join("")
    + (byHand(t).length ? `<p class="edited">${T("Tabellen stehen am Ende des Abschnitts. Schreiben Sie den Platzhalter in einen eigenen Absatz, dann steht die Tabelle dort. Die Nummern im Buch zählen von selbst weiter.")}</p>` : "") + Sbom.editor(t, b);
  function changeTable(id, n, what) {
    const now = () => find(id), topic = f => f.sec ? f.c.sections.find(s => s.id === f.sec) : f.c, list = () => byHand(topic(now()));
    const named = t => t.caption.trim() ? t : { ...t, caption: topic(now()).title };   // neue Tabellen haben sofort eine Beschriftung
    const save = all => {
      Store.put("edits", id, { ...Store.data.edits[id], tables: all, who: Team.who, at: new Date().toISOString() });
      const at = $("tables-" + id);
      if (at) at.innerHTML = at.dataset.html = tables(topic(now()), now().b);
      drawVersion(); Notes.draw();
    };
    if (what === "drop") return save(list().filter((_, i) => i !== n));
    const before = JSON.stringify(list()[n]);
    Tables.edit(what === "insert" ? Tables.norm(topic(now()).insert.table) : n === undefined ? Tables.empty() : list()[n], t => {
      const all = list();
      // Hat inzwischen jemand anderes diese Tabelle geändert, bleiben beide erhalten
      if (n === undefined || JSON.stringify(all[n]) !== before) save([...all, n === undefined ? named(t) : t]); else save(all.with(n, t));
      document.querySelector(`#tables-${CSS.escape(id)} [data-n="${n ?? all.length}"] button`)?.focus();
    });
  }

  // Abbildungen stehen als Codeblock im Text, siehe diagrams.js. Zu sehen sind sie dort, hier lassen sie sich ändern
  const figures = (t, b) => Diagrams.ofTopic(t).map((x, n, all) => `<p class="linking" data-n="${n}"><b>${esc(Diagrams.caption(x, b))}</b><button type="button" class="link" data-do="figure-edit">${T("Bearbeiten")}</button>${all.length > 1 || t.text.length > 1 ? `<button type="button" class="link" data-do="figure-up">${T("Nach oben")}</button><button type="button" class="link" data-do="figure-down">${T("Nach unten")}</button>` : ""}<button type="button" class="link" data-do="figure-drop">${T("Entfernen")}</button></p>`).join("");
  const showFigures = id => { const f = Book.topic(id), at = $("figures-" + id); if (!f || !at) return; const html = figures(f.t, f.b); if (at.dataset.html !== html) at.innerHTML = at.dataset.html = html; };
  // Text in Teile zerlegen, jede Abbildung ist ein eigener Teil
  const parts = text => Markdown.paras(text).flatMap(p => p.split(/^([ \t]*(`{3,}|~{3,})[ \t]*(?:mermaid|bild)[ \t]*\n[\s\S]*?(?:^[ \t]*\2.*$|(?![\s\S])))/gim).filter((x, i) => i % 3 !== 2 && x.trim()).map(x => x.replace(/^\n+|\n+$/g, "")));
  function changeFigure(id, n, what, picture) {
    const list = () => Diagrams.ofTopic(Book.topic(id).t), old = list()[n];
    const change = fn => {
      const area = $("edit-" + id), all = parts(area.value), now = list(), goal = n === undefined ? -1 : now[n] === old ? n : now.indexOf(old);
      let seen = 0;
      const at = goal < 0 ? -1 : all.findIndex(p => Diagrams.inPara(p).length && seen++ === goal), next = fn(all, at);
      if (!next) return;
      area.value = next.join("\n\n");
      area.dispatchEvent(new Event("input", { bubbles: true }));
      showFigures(id);
    };
    const back = (n, what) => (document.querySelector(`#figures-${CSS.escape(id)} [data-n="${n}"] [data-do="figure-${what}"]`) || $("edit-" + id)).focus();
    // Hat es inzwischen jemand anderes geändert, bleiben beide
    const save = source => { change((all, at) => at < 0 ? [...all, Diagrams.block(source)] : all.with(at, Diagrams.block(source))); back(Math.max(0, list().indexOf(source)), "edit"); };
    if (what === "drop") { change((all, at) => at < 0 ? null : all.toSpliced(at, 1)); return back(Math.min(n, list().length - 1), "drop"); }
    if (what === "up" || what === "down") {
      change((all, at) => { const to = at + (what === "up" ? -1 : 1); return at < 0 || to < 0 || to >= all.length ? null : all.toSpliced(at, 1).toSpliced(to, 0, all[at]); });
      return back(Math.max(0, list().indexOf(old)), what);
    }
    if (picture || (old && Diagrams.isPicture(old))) Pictures.edit(old, find(S.current).b.id, save, picture instanceof Blob ? picture : null); else Diagrams.edit(old, save);
  }
  Editor.onPicture = (el, file) => changeFigure(el.dataset.topic, undefined, "new", file);

  // Kopfzeile: links der Stand, rechts fragen und bearbeiten. Release erstellen steht unter „Mehr“
  function drawVersion() {
    const { b } = find(S.current), can = Store.canEdit(b.id), last = Versions.releases(b.id).at(-1), changed = Versions.changed(b);
    const since = !last ? T("Noch kein Release") : `${changed ? T("Geändert seit") : T("Unverändert seit")} <a href="#release-${esc(last.id)}">${T("Release {a}", { a: esc(last.n) })}</a>`;
    // Ruhig, solange man liest: Gespeichert steht nur beim Schreiben da, das Übrige unter „Mehr“
    $("version").innerHTML = `<div class="vrow"><p class="vinfo" role="status" title="${esc(!last ? since : `${changed ? T("Geändert") : T("Unverändert")} ${T("seit Release {a}", { a: last.n })}`)}"><b>${T("Working Version")}</b> ${S.editing || Store.error ? esc(Store.status()) : ""}</p>
        ${Languages.buttons(b.languages, b.language || Languages.MAIN)}<button class="ask-open" type="button">${T("Buch fragen")}</button>
        ${Store.level(b.id) > 2 && !foreign(b) ? `<button id="edit" type="button"${can ? "" : " disabled"}>${S.editing ? T("Fertig") : T("Bearbeiten")}</button>` : ""}</div>`;
    $("since").innerHTML = since; $("since").hidden = false;
    $("freeze").hidden = Store.level(b.id) < 3; $("freeze").disabled = !(can && changed);
  }

  // Was man vom Kapitel sieht. rev und Zeitpunkt gehören nicht dazu, sonst würde nach jedem Speichern neu gezeichnet
  const look = (b, c) => (b.language || "") + JSON.stringify(b.languages) + b.title + JSON.stringify(b.abbr) + JSON.stringify([c, ...(c.sections || [])].map(t => Drafts.of(t.id))) + JSON.stringify(c, (k, v) => k === "edit" ? undefined : v);
  const draw = () => { const f = find(S.current); Languages.in(f.b, () => show(f)); };
  const foreign = b => b.language && b.language !== Languages.MAIN;
  // Über einem übersetzten Kapitel: wie weit die Übersetzung geprüft ist
  const translated = (b, c) => {
    if (!foreign(b)) return "";
    const n = [c, ...(c.sections || [])].reduce((n, t) => n + (b.languages[b.language].open[t.id] || 0), 0);
    return n ? `<div class="box draft"><p><b>${T("Maschinell übersetzt.")}</b> ${n === 1 ? T("1 Text in diesem Kapitel ist noch nicht geprüft.") : T("{n} Texte in diesem Kapitel sind noch nicht geprüft.", { n })}${b.level > 2 ? ` <a href="#uebersetzen-${b.id}.${esc([c, ...(c.sections || [])].find(t => b.languages[b.language].open[t.id]).id)}">${T("Übersetzung prüfen")}</a>` : ""}</p></div>` : "";
  };
  function show({ b, i, c }) {
    seen = look(b, c);
    const prev = b.chapters[i - 1], next = b.chapters[i + 1];
    $("chapter").innerHTML = `<p class="from">${bookIcon(b)}<span${T.doc}>${esc(b.title)}</span></p>${translated(b, c)}
      <section class="topic" data-topic="${c.id}"><div class="content"${S.editing ? "" : T.doc}><h1 id="title" tabindex="-1"${c.sections ? "" : about(c)}>${heading(c, num(b, c))}</h1>
      ${c.sections ? "" : type(c)}
      ${body(c, b)}</div><div class="thread" data-topic="${c.id}"></div></section>
      ${(c.sections || []).map(s => `<section class="topic" data-topic="${s.id}"><div class="content"${S.editing ? "" : T.doc}><h2 id="${s.id}" tabindex="-1"${about(s)}>${heading(s, num(b, c, s))}</h2>${type(s)}${body(s, b)}</div><div class="thread" data-topic="${s.id}"></div></section>`).join("")}
      <nav class="pager" aria-label="${T("Blättern")}">
        ${prev ? `<a href="#${prev.id}"><small>${T("Voriges Kapitel")}</small><span${T.doc}>${num(b, prev)} ${esc(prev.title)}</span></a>` : ""}
        ${next ? `<a class="next" href="#${next.id}"><small>${T("Nächstes Kapitel")}</small><span${T.doc}>${num(b, next)} ${esc(next.title)}</span></a>` : ""}</nav>`;
    for (const el of $("chapter").querySelectorAll(".edit")) Editor.mount(el, [c, ...(c.sections || [])].find(t => t.id === el.dataset.topic).text.join("\n\n"));
    Notes.draw();
  }

  $("version").addEventListener("click", e => {
    if (e.target.id === "edit") {
        S.editing = !S.editing;
        Docs.drawBooks(); draw(); drawVersion();
        (S.editing ? document.querySelector(".edit-title") : $("edit")).focus({ preventScroll: true });
    }
  });
  $("freeze").addEventListener("click", () => { location.hash = "pruefen-" + find(S.current).b.id; });
  $("chapter").addEventListener("input", e => {
    const id = e.target.dataset.topic;
    if (!id) return;
    const title = e.target.matches(".edit-title");
    Store.put("edits", id, { ...Store.data.edits[id], [title ? "title" : "text"]: e.target.value, who: Team.who, at: new Date().toISOString() }, 600);
    if (title) Docs.drawBooks(); else { $("links-" + id).innerHTML = linked(e.target.value, find(S.current).b); clearTimeout(slow); slow = setTimeout(showFigures, 600, id); }
    drawVersion();
    Notes.draw();
  });
  $("chapter").addEventListener("dblclick", e => {
    const el = e.target.closest(".edit .atom"), area = el?.closest(".edit");
    if (el) changeFigure(area.dataset.topic, [...area.querySelectorAll(".atom")].indexOf(el), "edit");
  });
  $("chapter").addEventListener("click", e => {
    if (e.target.closest(".edit")) return;
    const what = e.target.dataset.do, id = e.target.closest(".topic")?.dataset.topic;
    if (!what || !id) return;
    if (what === "terms") location.hash = "woerter";
    if (what === "format") Toolbar.open($("edit-" + id));
    if (what === "link") Links.open($("edit-" + id), find(S.current).b);
    if (what.startsWith("ai")) think(id, what);
    if (what === "mine" || what === "theirs") { Store.decide(id, what === "mine"); draw(); drawVersion(); $("edit-" + id).focus({ preventScroll: true }); }
    if (what === "picture-new") changeFigure(id, undefined, "new", true);
    if (what.startsWith("figure-")) { const n = e.target.closest("[data-n]")?.dataset.n; changeFigure(id, n === undefined ? undefined : +n, what.slice(7)); }
    if (what.startsWith("table-")) { const n = e.target.closest("[data-n]")?.dataset.n; changeTable(id, n === undefined ? undefined : +n, what.slice(6)); }
  });
  $("chapter").addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && e.target.matches(".edit")) { e.preventDefault(); Links.open(e.target, find(S.current).b); }
  });

  // Neues von anderen oder vom Speicher: nur das austauschen, woran hier gerade niemand schreibt
  Chapter.refresh = f => {
    if (S.editing) {
      for (const el of document.querySelectorAll(".edit")) {
        const t = [f.c, ...(f.c.sections || [])].find(t => t.id === el.dataset.topic), text = t.text.join("\n\n");
        if (el !== document.activeElement && Markdown.paras(el.value).join("\n\n") !== text) { el.value = text; $("links-" + t.id).innerHTML = linked(text, f.b); }
        boxes(t, f.b);
        const html = tables(t, f.b), at = $("tables-" + t.id);
        if (at.dataset.html !== html) { at.innerHTML = html; at.dataset.html = html; }
        if (el !== document.activeElement) showFigures(t.id);
      }
      for (const el of document.querySelectorAll(".edit-title")) {
        const t = [f.c, ...(f.c.sections || [])].find(t => t.id === el.dataset.topic);
        if (el !== document.activeElement && (el.value.trim() || t.base) !== t.title) el.value = t.title;
      }
      Notes.draw();
    } else {
      const fresh = look(f.b, f.c) === seen;
      if (!fresh && Notes.selection()) Notes.late = true;
      if (fresh || S.commenting || Notes.late) Notes.draw(); else draw();
    }
    drawVersion();
  };
  Object.assign(Chapter, { draw, drawVersion, sheet, reading });
}

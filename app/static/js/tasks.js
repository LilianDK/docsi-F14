/* Aufgaben im Eingang: Die vollständige Dokumentation hat sich geändert, und die Bücher der Zielgruppen müssen vielleicht nachziehen (app/tasks.py).
   Entscheiden tut immer eine Person: übernehmen, schon erledigt oder betrifft das Buch nicht. */
const Tasks = { count: () => Object.values(Store.project?.tasks || {}).flatMap(b => Object.values(b)).reduce((a, b) => a + b, 0) + Languages.changed().reduce((n, x) => n + x.n, 0) };
{
  const { $, esc } = Book, box = $("tasks-body"), FEW = 10;
  let data = null, only = "", every = false, html = "", timer, unfolded = false;
  const forms = {};   // Aufgabe -> { what: "apply" | "take" | "ignore", topic, text, busy, note }
  const say = (text, bad) => { $("inbox-state").textContent = text; $("inbox-state").classList.toggle("bad", !!bad); };
  const act = (what, label, off) => `<button type="button" class="link" data-act="${what}"${off ? " disabled" : ""}>${label}</button>`;
  const plain = s => esc(Links.plain(Markdown.bare(s)));
  const diff = (a, b) => (Diff.words(a, b) || [{ op: "del", t: a }, { op: "ins", t: b }]).map(s => s.op ? `<${s.op}>${plain(s.t)}</${s.op}>` : plain(s.t)).join("").replace(/<\/del><ins>/g, "</del> <ins>");
  const change = ([a, b]) => `<li><span class="meta">${!a ? T("Neu") : !b ? T("Entfallen") : T("Geändert")}</span><p class="proposal"${T.doc}>${a && b ? diff(a, b) : a ? `<del>${plain(a)}</del>` : `<ins>${plain(b)}</ins>`}</p></li>`;
  const VERDICT = s => s.verdict === "conflict" ? s.sure ? T("Hier steht noch etwas anderes") : T("Hier steht vielleicht noch etwas anderes") : s.verdict ? T("Betrifft vielleicht diese Stelle") : T("Diese Stelle ist betroffen");
  const form = t => {
    const f = forms[t.id];
    if (f.what === "ignore") return `<form class="take" data-form="${t.id}"><label>${T("Warum betrifft die Änderung dieses Buch nicht?")}<input id="task-text-${t.id}" maxlength="500" required autocomplete="off" value="${esc(f.text)}"></label><p class="acts"><button type="submit" class="add">${T("Speichern")}</button>${act("close", T("Abbrechen"))}</p></form>`;
    const mine = data.topics.filter(x => x.book === t.book);
    return `<form class="take" data-form="${t.id}">${f.what === "take" ? `<label>${T("Abschnitt")}<select id="task-topic-${t.id}" required><option value="">${T("Bitte wählen")}</option>${mine.map(x => `<option value="${esc(x.id)}"${x.id === f.topic ? " selected" : ""}>${esc(x.nr)} ${esc(x.title)}</option>`).join("")}</select></label>` : ""}
      <label>${f.what === "take" ? T("Neuer Absatz am Ende des Abschnitts") : T("Neuer Wortlaut der Stelle")}<textarea id="task-text-${t.id}" rows="3" maxlength="20000" required>${esc(f.text)}</textarea></label>
      <p class="edited" role="status">${f.busy ? T("Die KI schreibt …") : esc(f.note || "")}</p>
      <p class="acts"><button type="submit" class="add"${f.busy ? " disabled" : ""}>${T("Übernehmen")}</button>${f.what === "take" && t.changes ? act("word", T("Von der KI formulieren lassen"), f.busy) : ""}${act("close", T("Abbrechen"))}</p></form>`;
  };
  const card = t => {
    const open = t.status === "open", s = t.spot;
    return `<article class="result" data-id="${t.id}" id="task-${t.id}" tabindex="-1">
      <p class="meta"><span${T.doc}>${esc(t.title)}</span>${open ? "" : `, ${t.status === "done" ? T("erledigt") : T("betrifft das Buch nicht")}, ${esc(t.who)}, ${esc(Docs.when(t.at))}`}</p>
      <h3>${t.source ? T("Geändert in {a}", { a: `<a href="#${esc(t.source.id)}"${T.doc}>${esc(t.source.nr)} ${esc(t.source.title)}</a>` }) : T("Die vollständige Dokumentation hat sich geändert")}</h3>
      ${t.changes ? `<ul class="tchanges">${t.changes.map(change).join("")}</ul>` : `<p>${T("Was sich geändert hat, sieht nur, wer die vollständige Dokumentation lesen darf.")}</p>`}
      ${s && open ? `<div class="spot ${s.verdict}"><p class="where"><b>${VERDICT(s)}</b>${t.where ? ` <a href="#${esc(t.where.id)}"${T.doc}>${esc(t.where.nr)} ${esc(t.where.title)}</a>` : ""}</p>${s.reason ? `<p>${esc(T.said(s.reason))}</p>` : ""}
        ${s.gone ? `<p class="edited">${T("Diese Stelle wurde seitdem geändert. Zuletzt gesehen:")}</p>` : ""}<p class="text"${T.doc}>${plain(s.text)}</p>
        ${s.suggestion && !s.gone ? `<p class="edited">${T("Vorschlag zur Änderung")}</p><p class="proposal"${T.doc}>${diff(s.text, s.suggestion)}</p>${s.lost.length ? `<p class="bad">${T("Fehlt danach:")} ${esc(s.lost.join(", "))}</p>` : ""}` : ""}</div>`
        : open ? `<p>${t.where ? T("Der Abschnitt {a} stammt aus dieser Quelle. Bitte dort prüfen.", { a: `<a href="#${esc(t.where.id)}"${T.doc}>${esc(t.where.nr)} ${esc(t.where.title)}</a>` }) : T("Dazu steht in diesem Buch noch nichts. Gehört es hinein?")}</p>` : ""}
      ${t.note ? `<p class="edited">${esc(T.said(t.note))}</p>` : ""}${t.reason ? `<p>${esc(t.reason)}</p>` : ""}
      ${!open ? "" : forms[t.id] ? form(t) : `<p class="acts">${s && !s.gone && s.kind !== "table" ? act("apply", s.suggestion ? T("Vorschlag prüfen und übernehmen") : T("Stelle ändern")) : s?.suggestion && !s.gone ? act("swap", T("Wert ersetzen")) : ""}${!s || s.gone ? act("take", T("Als neuen Absatz übernehmen")) : ""}${act("done", T("Schon erledigt"))}${act("ignore", T("Betrifft das Buch nicht"))}</p>`}</article>`;
  };
  function draw() {
    const names = new Map((data?.tasks || []).map(t => [t.book, t.title])), list = (data?.tasks || []).filter(t => !only || t.book === only), open = list.filter(t => t.status === "open"), done = list.filter(t => t.status !== "open");
    const old = Languages.changed();   // Übersetzungen, deren Original sich geändert hat
    const next = (!old.length ? "" : `<section><h2>${T("Übersetzungen")}</h2><p>${T("Das Original hat sich geändert, die KI hat neu übersetzt. Bitte prüfen.")}</p><ul class="plain-list">${old.map(({ b, code, n }) => `<li><a href="#uebersetzen-${esc(b.id)}"><span${T.doc}>${esc(b.title)}</span>, ${Languages.WHAT[code]}: ${n === 1 ? T("1 Text") : T("{n} Texte", { n })}</a></li>`).join("")}</ul></section>`) + (!data?.tasks.length ? "" : `<section><h2 id="tasks-title" tabindex="-1">${T("Aufgaben")}: ${open.length}</h2>
      <p>${T("Die vollständige Dokumentation hat sich geändert. Prüfen Sie, was die anderen Bücher davon brauchen. Von selbst ändert sich dort nichts.")}</p>
      ${names.size > 1 ? `<p class="tfilter"><label>${T("Buch")} <select id="task-book"><option value="">${T("Alle Bücher")}</option>${[...names].map(([id, name]) => `<option value="${esc(id)}"${id === only ? " selected" : ""}>${esc(name)}</option>`).join("")}</select></label></p>` : ""}
      ${(every ? open : open.slice(0, FEW)).map(card).join("")}${open.length > FEW && !every ? `<p class="acts">${act("every", T("Alle {n} zeigen", { n: open.length }))}</p>` : ""}
      ${done.length ? `<details class="group" id="tasks-done"${unfolded ? " open" : ""}><summary>${T("Erledigte Aufgaben")}: ${done.length}</summary>${done.map(card).join("")}</details>` : ""}</section>`);
    if (next === html) return;
    const at = document.activeElement, id = box.contains(at) && at.id, cursor = at.selectionStart, card_ = box.contains(at) && at.closest("[data-id]")?.dataset.id, what = at.dataset?.act;
    box.innerHTML = html = next;
    if (id || card_) {
      const el = id && $(id) || card_ && (box.querySelector(`[data-id="${card_}"] [data-act="${what}"]`) || $("task-" + card_));
      el?.focus({ preventScroll: true });
      if (cursor != null && el?.matches("textarea")) el.setSelectionRange(cursor, cursor);
    }
  }
  async function load() {
    clearTimeout(timer);
    if (S.view !== "inbox") return;
    try { data = await Api.json("GET", Store.url("/tasks")); draw(); } catch (e) { say(e.text, true); }
    timer = setTimeout(load, 20000);
  }
  Tasks.show = load;
  async function send(id, method, path, body, done) {
    say(T("Wird gespeichert …"));
    const at = data.tasks.filter(t => t.status === "open").findIndex(t => t.id === id);
    try { await Store.flush(); await Api.send(method, Store.url(`/tasks/${id}${path}`), body); } catch (e) { say(e.text, true); return; }
    delete forms[id];
    await Promise.all([load(), Store.poll()]);
    say(done);
    const left = data.tasks.filter(t => t.status === "open"), next = left[Math.min(at, left.length - 1)];
    (next && $("task-" + next.id) || $("tasks-title"))?.focus({ preventScroll: true });
  }
  box.addEventListener("click", async e => {
    const what = e.target.closest("[data-act]")?.dataset.act, id = e.target.closest("[data-id]")?.dataset.id, t = data?.tasks.find(t => t.id === id);
    if (what === "every") { every = true; const first = data.tasks.filter(t => t.status === "open" && (!only || t.book === only))[FEW].id; draw(); return $("task-" + first).focus(); }
    if (!what || !t) return;
    if (what === "done") return send(id, "PATCH", "", { status: "done" }, T("Erledigt."));
    if (what === "swap") return send(id, "POST", "/apply", { text: t.spot.suggestion }, T("Übernommen."));
    if (what === "close") { delete forms[id]; draw(); return $("task-" + id).focus({ preventScroll: true }); }
    if (what === "word") {
      const f = forms[id];
      if (!f.topic) { say(T("Bitte zuerst den Abschnitt wählen."), true); return $("task-topic-" + id).focus(); }
      f.busy = true; draw();
      try { const r = await Api.json("POST", Store.url(`/tasks/${id}/wording`), { topic: f.topic }); f.text = r.text; f.note = r.lost.length ? `${T("Bitte prüfen. Im Vorschlag fehlt:")} ${r.lost.join(", ")}` : T("Vorschlag der KI. Bitte prüfen."); } catch (x) { f.note = x.text; }
      f.busy = false; if (S.view === "inbox") draw();
      return;
    }
    forms[id] = { what, topic: t.where?.id || "", text: what === "apply" ? t.spot.suggestion || t.spot.text : what === "take" ? (t.changes || []).map(c => c[1]).filter(Boolean).join("\n\n") : "", note: "" };
    draw(); ($(what === "take" ? `task-topic-${id}` : `task-text-${id}`)).focus();
  });
  box.addEventListener("input", e => {
    const f = forms[e.target.closest("[data-form]")?.dataset.form];
    if (f) f[e.target.matches("select") ? "topic" : "text"] = e.target.value;
  });
  box.addEventListener("change", e => { if (e.target.id === "task-book") { only = e.target.value; every = false; draw(); } });
  box.addEventListener("toggle", e => { if (e.target.id === "tasks-done") unfolded = e.target.open; }, true);
  box.addEventListener("submit", e => {
    e.preventDefault();
    const id = e.target.dataset.form, f = forms[id];
    if (!f.text.trim()) return say(T("Der Text ist leer."), true);
    if (f.what === "ignore") send(id, "PATCH", "", { status: "ignored", reason: f.text }, T("Begründung gespeichert."));
    if (f.what === "apply") send(id, "POST", "/apply", { text: f.text }, T("Übernommen."));
    if (f.what === "take") send(id, "POST", "/take", { topic: f.topic, text: f.text }, T("Übernommen. Der Absatz steht am Ende des Abschnitts."));
  });
}

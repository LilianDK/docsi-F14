/* Seite „Eingang“: Ergebnisse aus Besprechungen, je mit den Stellen der Dokumentation, die sie betreffen.
   Widersprüche stehen oben, schon Dokumentiertes und Erledigtes ist eingeklappt. Geändert wird nur auf Klick. */
const Inbox = { goal: null };
{
  const $ = id => document.getElementById(id), esc = Links.esc, { KINDS } = References, ORDER = Object.keys(KINDS);
  const say = (s, bad) => { $("inbox-state").textContent = s; $("inbox-state").classList.toggle("bad", !!bad); };
  const forms = {};        // Ergebnis -> { topic, text, busy, note }: gerade offenes Formular zum Übernehmen
  const unfolded = new Set();
  let data = null, shown = "", timer, fresh = null, keyed = "";

  const VERDICT = s => s.verdict === "conflict" ? s.sure ? "Widerspricht" : "Widerspricht vielleicht" : s.verdict === "known" ? s.sure ? "Steht schon da" : "Steht vielleicht schon da" : s.verdict === "source" ? "Hier übernommen" : s.verdict === "changed" ? "Hier angepasst" : s.sure ? "Betrifft" : "Könnte betreffen";
  const prose = s => Markdown.paras(Links.plain(s)).map(p => Markdown.html(p, null)).join("");
  // Eine Tabellenzeile oder ein Absatz, so wie er in der Dokumentation steht
  const passage = s => `${s.about ? `<p class="edited">${esc(s.about)}</p>` : ""}${s.kind === "table" ? `<p class="text">${s.text.split(" | ").map(esc).join(' <span class="cellgap" aria-hidden="true">|</span> ')}</p>` : prose(s.text)}`;
  const change = (a, b) => (Diff.words(a, b) || [{ op: "del", t: a }, { op: "ins", t: b }]).map(s => s.op ? `<${s.op}>${esc(Links.plain(s.t))}</${s.op}>` : esc(Links.plain(s.t))).join("").replace(/<\/del><ins>/g, "</del> <ins>");
  const act = (what, label, more = "") => `<button type="button" class="link" data-act="${what}"${more}>${label}</button>`;

  const place = (s, e) => {
    const open = s.status === "found", conflict = s.verdict === "conflict" && open;
    return `<li class="spot ${s.verdict}" data-spot="${s.id}">
      <p class="where"><b>${VERDICT(s)}</b> <a href="#${s.topic}">${esc(s.nr)} ${esc(s.title)}</a> <span class="meta">${esc(s.book)}</span></p>
      ${s.reason ? `<p>${esc(s.reason)}</p>` : ""}
      ${s.gone ? '<p class="edited">Diese Stelle wurde seitdem geändert. Zuletzt gesehen:</p>' : ""}
      ${conflict ? `<div class="versus"><div><p class="edited">In der Dokumentation</p>${passage(s)}</div><div><p class="edited">In der Besprechung</p><p class="text">${esc(e.quote || e.text)}</p></div></div>` : passage(s)}
      ${open && s.suggestion ? `<details${conflict ? " open" : ""}><summary>Vorschlag zur Änderung</summary><p class="proposal">${change(s.text, s.suggestion)}</p>${s.lost.length ? `<p class="bad">Fehlt danach: ${esc(s.lost.join(", "))}</p>` : ""}${s.can ? act("apply", "Vorschlag einsetzen") : '<p class="edited">Dieses Buch dürfen Sie nicht bearbeiten.</p>'}</details>` : ""}
      ${s.can ? `<p class="acts">${open ? `${act("confirm", "Nur Verweis setzen", ' title="Der Text bleibt, in der Working Version steht daneben ein Hinweis auf die Besprechung"')}${act("drop", "Passt nicht")}` : `<span class="meta">Verweis gesetzt</span>${act("drop", "Verweis entfernen")}`}</p>` : ""}</li>`;
  };
  const search = e => e.search === "waiting" ? e.status === "open" ? '<p class="meta" role="status">Betroffene Stellen werden gesucht …</p>' : ""
    : e.search === "words" ? `<p class="edited">Nur nach gleichen Wörtern gesucht. Ob etwas widerspricht, hat die KI nicht geprüft. ${esc(e.note)}</p>`
    : e.search === "failed" ? `<p class="bad">${esc(e.note)}</p>` : e.note ? `<p class="edited">${esc(e.note)}</p>` : "";
  const form = e => {
    const f = forms[e.id], books = [...new Set(data.topics.map(t => t.book))];
    return `<form class="take" data-form="${e.id}"><label>Abschnitt<select id="topic-${e.id}"><option value="">Bitte wählen</option>${books.map(b => `<optgroup label="${esc(b)}">${data.topics.filter(t => t.book === b).map(t => `<option value="${t.id}"${t.id === f.topic ? " selected" : ""}>${esc(t.nr)} ${esc(t.title)}</option>`).join("")}</optgroup>`).join("")}</select></label>
      <label>Neuer Absatz am Ende des Abschnitts<textarea id="text-${e.id}" rows="3" maxlength="20000">${esc(f.text)}</textarea></label>
      <p class="edited" role="status">${f.busy ? "Die KI schreibt …" : esc(f.note || "Schreiben Sie nur, was gilt. Der Hinweis auf die Besprechung steht daneben, nicht im Text.")}</p>
      <p class="acts"><button type="submit" class="add"${f.busy ? " disabled" : ""}>Übernehmen</button>${act("word", "Von der KI formulieren lassen", f.busy ? " disabled" : "")}${act("close", "Abbrechen")}</p></form>`;
  };
  const entry = e => {
    const found = e.spots.filter(s => s.status === "found"), set = e.spots.filter(s => s.status !== "found"), done = e.status !== "open";
    const nothing = !e.spots.length && !done && e.search === "judged";
    return `<article class="result" data-id="${e.id}" id="result-${e.id}" tabindex="-1">
      <p class="meta">${KINDS[e.term]}${e.topic ? `, ${esc(e.topic)}` : ""}${done ? `, ${e.status === "done" ? "erledigt" : "abgelehnt"}` : ""}</p>
      <h3>${esc(e.text)}</h3>${e.quote ? `<blockquote>${esc(e.quote)}</blockquote>` : ""}
      ${e.warning ? `<p class="caution"><b>Schon in den Besprechungen uneinig.</b> ${esc(e.warning)}</p>` : ""}
      ${e.news ? `<div class="caution"><p><b>In bloodhound hat sich dieses Ergebnis geändert.</b> Jetzt heißt es: ${esc(e.news)}</p><p class="acts">${act("news", "Mit der neuen Fassung wieder öffnen")}${act("old", "Hinweis schließen")}</p></div>` : ""}
      ${search(e)}${nothing ? '<p class="edited">Neu: In den Büchern, die Sie lesen dürfen, steht dazu nichts.</p>' : ""}
      ${e.spots.length ? `<ul class="spots">${[...found, ...set].map(s => place(s, e)).join("")}</ul>` : ""}
      ${forms[e.id] ? form(e) : `<p class="acts">${done ? act("open", "Wieder öffnen") : `${act("take", "Als neuen Absatz übernehmen")}${act("done", "Erledigt")}${act("reject", "Ablehnen")}${e.search === "waiting" ? "" : act("search", "Neu suchen")}`}</p>`}</article>`;
  };
  const byMeeting = list => [...new Set(list.map(e => e.source))].map(source => {
    const mine = list.filter(e => e.source === source).sort((a, b) => ORDER.indexOf(a.term) - ORDER.indexOf(b.term));
    return `<h3 class="meeting">${esc(mine[0].meeting || source)} <span class="meta">${esc(References.day(mine[0].date))}</span></h3>${mine.map(entry).join("")}`;
  }).join("");
  const fold = (id, title, list) => list.length ? `<details class="group" data-fold="${id}"${unfolded.has(id) ? " open" : ""}><summary>${title}: ${list.length}</summary>${byMeeting(list)}</details>` : "";

  function draw() {
    if (!data) return;
    const open = data.entries.filter(e => e.status === "open"), of = k => open.filter(e => e.kind === k), rest = open.filter(e => e.kind === "related" || e.kind === "new");
    const html = !data.entries.length ? "<p>Aus Besprechungen ist noch nichts angekommen.</p>" : `${open.length ? "" : "<p>Alles bearbeitet.</p>"}
      ${of("conflict").length ? `<section><h2>Widersprüche</h2>${byMeeting(of("conflict"))}</section>` : ""}
      ${rest.length ? `<section><h2>Offen</h2>${byMeeting(rest)}</section>` : ""}
      ${fold("known", "Schon dokumentiert", of("known"))}${fold("done", "Erledigt und abgelehnt", data.entries.filter(e => e.status !== "open"))}`;
    if (html !== shown) {
      const now = document.activeElement, inside = $("inbox-body").contains(now), spot = inside && now.closest("[data-spot]")?.dataset.spot, id = inside && now.closest("[data-id]")?.dataset.id, what = now.dataset?.act, cursor = now.selectionStart;
      $("inbox-body").innerHTML = shown = html;
      if (inside) {
        const box = $("inbox-body").querySelector(spot ? `[data-spot="${spot}"]` : `[data-id="${id}"]`), el = now.id && $(now.id) || what && box?.querySelector(`[data-act="${what}"]`) || $("result-" + id);
        el?.focus({ preventScroll: true });
        if (cursor != null && el?.matches("textarea")) el.setSelectionRange(cursor, cursor);
      }
    }
    drawKeys();
  }
  // Verbindung zu bloodhound, nur für Administratoren
  function drawKeys() {
    const html = !data.keys ? "" : `<section><h2>Verbindung zu bloodhound</h2>
      <p>bloodhound braucht einen Schlüssel. Er darf nur Ergebnisse in diesen Eingang legen und nichts lesen. Tragen Sie ihn dort als <code>DOCSI_API_KEY</code> ein und als <code>DOCSI_URL</code> die Adresse dieser App.</p>
      ${fresh ? `<div class="caution" role="status"><p><b>Der neue Schlüssel.</b> Er wird nur jetzt gezeigt.</p><p><code class="secret">${esc(fresh)}</code></p><p class="acts">${act("copy", "Kopieren")}${act("hide", "Ausblenden")}</p></div>` : ""}
      ${data.keys.length ? `<ul class="plist">${data.keys.map(k => `<li data-key="${k.id}"><span>${esc(k.name)} <span class="meta">${k.here ? "darf in dieses Projekt senden" : "darf hier nichts senden"}</span></span><span class="acts">${act(k.here ? "off" : "on", k.here ? "Für dieses Projekt sperren" : "Für dieses Projekt erlauben")}${act("delete", "Löschen", ` aria-label="Schlüssel ${esc(k.name)} löschen"`)}</span></li>`).join("")}</ul>` : ""}
      <form id="key-new" class="user" autocomplete="off"><label>Name des Schlüssels<input id="key-name" maxlength="60" required value="bloodhound"></label><button class="add" type="submit">Schlüssel erstellen</button></form></section>`;
    if (html !== keyed) $("inbox-keys").innerHTML = keyed = html;
  }
  async function load() {
    clearTimeout(timer);
    if (S.view !== "inbox") return;
    try { data = await Api.json("GET", Store.url("/inbox")); draw(); } catch (e) { say(e.text, true); }
    NewTerms.refresh();
    timer = setTimeout(load, data?.entries.some(e => e.search === "waiting" && e.status === "open") ? 3000 : 30000);
  }
  Inbox.show = async () => {
    NewTerms.show(); say(""); if (!data) $("inbox-body").innerHTML = shown = "<p>Wird geladen …</p>";
    const goal = Inbox.goal; Inbox.goal = null;
    await load();
    const e = goal && data?.entries.find(e => e.id === goal);
    if (!e) return;
    if (e.status !== "open") unfolded.add("done"); else if (e.kind === "known") unfolded.add("known");
    draw(); $("result-" + goal)?.focus({ preventScroll: true }); $("result-" + goal)?.scrollIntoView();
  };

  // Nach jeder Entscheidung: neuer Stand für Eingang, Kapitel und Verweise. Der Fokus geht zum nächsten Ergebnis, wenn dieses verschwindet
  async function send(method, path, body, done) {
    say("Wird gespeichert …");
    try { await Store.flush(); await Api.send(method, Store.url(path), body); } catch (e) { say(e.text, true); return false; }
    await Promise.all([load(), Store.poll(), References.load()]);
    say(done);
    if (document.activeElement === document.body) ($("inbox-body").querySelector(".result") || $("inbox-state").nextElementSibling).focus?.({ preventScroll: true });
    return true;
  }
  const START = e => ({ topic: e.target && data.topics.some(t => t.id === e.target) ? e.target : "", text: e.text });
  $("inbox-body").addEventListener("click", async ev => {
    const what = ev.target.closest("[data-act]")?.dataset.act, id = ev.target.closest("[data-id]")?.dataset.id, spot = ev.target.closest("[data-spot]")?.dataset.spot, e = data?.entries.find(e => e.id === id);
    if (!what || !e) return;
    const status = { done: "done", reject: "rejected", open: "open" }[what];
    if (spot && what === "apply") return send("POST", `/references/${spot}/apply`, { text: e.spots.find(s => s.id === spot).suggestion }, "Geändert. In der Working Version steht daneben der Verweis auf die Besprechung.");
    if (spot) return send("PATCH", `/references/${spot}`, { status: what === "confirm" ? "confirmed" : "dropped" }, what === "confirm" ? "Der Verweis steht jetzt in der Working Version." : "Entfernt.");
    if (status) return send("PATCH", `/inbox/${id}`, { status }, { done: "Erledigt.", rejected: "Abgelehnt.", open: "Wieder offen." }[status]);
    if (what === "news" || what === "old") return send("PATCH", `/inbox/${id}`, { news: what === "news" }, what === "news" ? "Wieder offen, mit der neuen Fassung." : "Hinweis geschlossen.");
    if (what === "search") return send("POST", `/inbox/${id}/search`, undefined, "Die Suche läuft.");
    if (what === "take") { forms[id] = START(e); draw(); $("text-" + id).focus(); }
    if (what === "close") { delete forms[id]; draw(); $("inbox-body").querySelector(`[data-id="${id}"] [data-act="take"]`)?.focus({ preventScroll: true }); }
    if (what === "word") {
      const f = forms[id];
      if (!f.topic) { say("Bitte zuerst den Abschnitt wählen.", true); return $("topic-" + id).focus(); }
      f.busy = true; draw();
      try { const r = await Api.json("POST", Store.url(`/inbox/${id}/wording`), { topic: f.topic }); f.text = r.text; f.note = r.lost.length ? `Bitte prüfen. Im Vorschlag fehlt: ${r.lost.join(", ")}` : "Vorschlag der KI. Bitte prüfen."; } catch (e) { f.note = e.text; }
      f.busy = false; if (S.view === "inbox") draw();
    }
  });
  $("inbox-body").addEventListener("input", ev => {
    const f = forms[ev.target.closest("[data-form]")?.dataset.form];
    if (f) { f.topic = $("topic-" + ev.target.closest("[data-form]").dataset.form).value; if (ev.target.matches("textarea")) f.text = ev.target.value; }
  });
  $("inbox-body").addEventListener("toggle", ev => { const { fold } = ev.target.dataset; if (fold) unfolded[ev.target.open ? "add" : "delete"](fold); }, true);
  $("inbox-body").addEventListener("submit", async ev => {
    ev.preventDefault();
    const { form: id } = ev.target.dataset, f = forms[id];
    if (!f.topic) { say("Bitte zuerst den Abschnitt wählen.", true); return $("topic-" + id).focus(); }
    if (!f.text.trim()) { say("Der Absatz ist leer.", true); return $("text-" + id).focus(); }
    if (await send("POST", `/inbox/${id}/take`, { topic: f.topic, text: f.text }, "Übernommen. Der Absatz steht am Ende des Abschnitts.")) { delete forms[id]; draw(); }
  });
  $("inbox-keys").addEventListener("submit", async ev => {
    ev.preventDefault();
    try { fresh = (await Api.json("POST", Store.url("/inbox-keys"), { name: $("key-name").value })).key; await load(); References.load(); $("inbox-keys").querySelector('[data-act="copy"]').focus(); } catch (e) { say(e.text, true); }
  });
  $("inbox-keys").addEventListener("click", async ev => {
    const btn = ev.target.closest("[data-act]"), what = btn?.dataset.act, id = btn?.closest("[data-key]")?.dataset.key;
    if (!what) return;
    if (what === "copy") { try { await navigator.clipboard.writeText(fresh); btn.textContent = "Kopiert"; } catch { getSelection().selectAllChildren($("inbox-keys").querySelector(".secret")); } return; }
    if (what === "hide") { fresh = null; drawKeys(); return $("key-name").focus(); }
    if (what === "delete" && !btn.dataset.sure) { btn.dataset.sure = 1; btn.textContent = "Wirklich löschen? bloodhound kann dann nicht mehr senden"; return; }
    try { await Api.send(what === "delete" ? "DELETE" : "PUT", what === "delete" ? `inbox-keys/${id}` : Store.url(`/inbox-keys/${id}`), what === "delete" ? undefined : { on: what === "on" }); await load(); References.load(); $("key-name").focus(); } catch (e) { say(e.text, true); }
  });
}

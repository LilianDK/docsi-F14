/* Prüfen vor dem Einfrieren, Adresse #pruefen-<Buch>: interne Prüfung (js/check.js), Vergleich mit dem letzten Release, dann Notiz und Einfrieren.
   Eingefroren wird nur der Stand, der hier zu sehen ist. Ändert jemand inzwischen etwas, wird der Vergleich neu geladen. */
const Review = { current: null, parse: hash => /^pruefen-(.+)$/.exec(hash)?.[1] || null };
{
  const $ = id => document.getElementById(id), { esc, when, bookIcon } = Docs;
  let shown = null;        // { book, sig, c, old, now, stand, same }
  let error = "", note = "", why = "", busy = false, ticket = 0, fresh = false;
  const book = () => Docs.books().find(b => b.id === Review.current);
  const sig = b => JSON.stringify([b.title, Store.data.covers[b.id], Store.data.layouts[b.id], b.chapters]);
  // „Angesehen“ gilt für genau diesen Inhalt: Ändert sich der Abschnitt noch einmal, ist das Häkchen wieder weg
  const seen = new Set((() => { try { return JSON.parse(localStorage.getItem("docsi-seen")) || []; } catch { return []; } })());
  const print = s => { let h = 5381; for (let i = 0; i < s.length; i++) h = (h * 33 ^ s.charCodeAt(i)) >>> 0; return h.toString(36); };
  const key = e => { const t = Diff.flat(shown.now).find(t => t.id === e.id); return `${shown.c.from.id}/${e.id}/${print(JSON.stringify([e.kinds, t?.title, t?.nr, t?.text, t?.tables]))}`; };
  const real = c => c.list.filter(e => !e.kinds.includes("nummer"));

  async function load() {
    const b = book(), mine = ++ticket;
    if (!b) return;
    error = "";
    try {
      const found = await Versions.review(b);
      if (mine !== ticket || Review.current !== b.id) return;
      shown = { book: b.id, sig: sig(book()), ...found };
    } catch (e) { if (mine !== ticket) return; error = e?.text || T("Der Vergleich konnte nicht geladen werden."); }
    draw();
  }
  const entry = e => {
    const { c, old, now } = shown, done = seen.has(key(e)), edit = Store.data.edits[e.id], open = Book.threads(e.id).filter(k => !k.done).length, bad = Links.broken(now).filter(l => l.id === e.id);
    return `<details class="dtopic" id="v-${esc(e.id)}" data-id="${esc(e.id)}"${done ? "" : " open"}><summary><h2><span class="nr">${esc(e.nr || e.was.nr)}</span> ${Diff.title(e)}</h2><span class="kinds">${e.kinds.map(k => `<span class="kind ${k}">${T(Changes.KINDS[k])}</span>`).join("")}</span></summary>
      <div class="dinfo"><p>${[Diff.moved(e), edit && edit.at > c.from.at && T("Zuletzt geändert von {a}, {b}.", { a: Team.name(edit.who), b: when(edit.at) })].filter(Boolean).map(esc).join(" ")}
        ${open ? `<a href="#${esc(e.id)}">${open === 1 ? T("1 offener Kommentar") : T("{a} offene Kommentare", { a: open })}</a>` : ""}${bad.length ? ` <span class="bad">${T("Defekter Link:")} ${bad.map(l => `„${esc(l.t)}“`).join(", ")}</span>` : ""}</p>
        <label><input type="checkbox" data-seen="${esc(e.id)}"${done ? " checked" : ""}> ${T("Angesehen")}</label></div>
      ${Diff.topic(e, old, now)}</details>`;
  };
  function draw() {
    const b = book();
    if (!b) return;
    const last = Versions.releases(b.id).at(-1), n = (last?.n || 0) + 1, back = `<a href="${esc($("nav-docs").getAttribute("href"))}">${T("Zurück zum Buch")}</a>`;
    const top = extra => `<div class="rbar">${back}<span class="spacer"></span>${extra}</div>`, box = $("review");
    if (!shown || shown.book !== b.id) { box.innerHTML = `${top("")}<div class="rpage"><p class="loading" role="status">${esc(error || T("Vergleich wird geladen …"))}</p></div>`; return; }
    const { c, old, now, same } = shown, list = c ? real(c) : [], done = list.filter(e => seen.has(key(e))).length, left = Check.open().length;
    const numbers = c ? c.list.filter(e => e.kinds.includes("nummer")) : [];
    const focus = document.activeElement?.id;
    box.innerHTML = `${top(c ? `<span id="seen-count" role="status">${T("{a} von {b} angesehen", { a: done, b: list.length })}</span>${Diff.switch()}<button type="button" id="to-freeze" class="go">${T("Weiter zum Einfrieren")}</button>` : "")}
      <div class="rpage${Diff.split ? " wide" : ""}">
      ${fresh ? `<p class="box warn" role="status">${T("Inzwischen hat sich das Buch geändert. Der Vergleich zeigt den neuen Stand.")}</p>` : ""}${error ? `<p class="box warn" role="alert">${esc(error)}</p>` : ""}
      <p class="from">${bookIcon(b)}<span>${esc(b.title)}</span></p><h1 id="review-title" tabindex="-1">${T("Release {a} prüfen", { a: n })}</h1>
      ${Check.html(now)}
      <h2 id="compare-title">${c ? T("Vergleich mit Release {a}", { a: esc(c.from.n) }) : T("Vergleich")}</h2>
      <p class="intro">${same ? T("Seit Release {a} hat sich nichts geändert.", { a: esc(last.n) }) : !c ? T("Das ist das erste Release dieses Buchs. Zum Vergleichen gibt es noch nichts.") : `${T("Working Version gegenüber")} <a href="#release-${esc(c.from.id)}">${T("Release {a}", { a: esc(c.from.n) })}</a> ${T("vom {a}:", { a: esc(when(c.from.at)) })} ${esc(Changes.counted(c.summary) || T("nur Titel, Deckblatt oder Verzeichnisse geändert"))}.`}</p>
      ${c?.title ? `<p>${T("Buchtitel:")} <del>${esc(c.title)}</del> <ins>${esc(now.title)}</ins></p>` : ""}
      ${list.length ? `<nav aria-label="${T("Geänderte Abschnitte")}"><ul class="dlist">${list.map(e => `<li><button type="button" data-go="${esc(e.id)}">${esc(e.nr || e.was.nr)} ${esc(e.title ?? e.was.title)}</button><span>${e.kinds.map(k => T(Changes.KINDS[k])).join(", ")}</span><span class="dseen" data-for="${esc(e.id)}">${seen.has(key(e)) ? T("Angesehen") : ""}</span></li>`).join("")}</ul></nav>` : ""}
      ${c?.layout ? `<section class="dtopic"><h2>${T("Layout")}</h2><p>${T("Das Layout wurde geändert.")}</p></section>` : ""}
      ${c?.cover ? `<section class="dtopic"><h2>${T("Deckblatt")}</h2>${Diff.cover(old, now)}</section>` : ""}
      ${c?.abbr ? `<section class="dtopic"><h2>${T("Abkürzungen")}</h2><p>${T("Das Abkürzungsverzeichnis hat sich geändert.")}</p></section>` : ""}
      ${c?.concepts ? `<section class="dtopic"><h2>${T("Begriffsmodell")}</h2><p>${esc(Changes.concepts(c.concepts, T))}</p></section>` : ""}
      ${list.map(entry).join("")}
      ${numbers.length ? `<p class="was">${T("Nur neue Nummer, Inhalt gleich:")} ${numbers.map(e => esc(T("{a} ({b} ist jetzt {c})", { a: e.title, b: e.was.nr, c: e.nr }))).join(", ")}.</p>` : ""}
      ${same ? "" : `<form id="freeze-form"><h2 id="freeze-title" tabindex="-1">${T("Release {a} einfrieren", { a: n })}</h2>
        ${left ? `<label for="freeze-why">${left === 1 ? T("Warum bleibt der offene Punkt der Prüfung so?") : T("Warum bleiben die {a} offenen Punkte der Prüfung so?", { a: left })}</label><input id="freeze-why" maxlength="500" required autocomplete="off" aria-describedby="freeze-why-more" value="${esc(why)}"><p class="was" id="freeze-why-more">${T("Gilt für alle Punkte ohne eigene Begründung und steht am Release. Zu sehen ist es nur für alle, die auch die Working Version lesen dürfen.")}</p>` : ""}
        <label for="freeze-note">${T("Was ist neu? (optional)")}</label><input id="freeze-note" maxlength="200" autocomplete="off" value="${esc(note)}">
        <button type="submit" class="go"${busy || !Check.ready() ? " disabled" : ""}>${busy ? T("Wird eingefroren …") : T("Release {a} einfrieren", { a: n })}</button><p class="was">${T("Danach lässt es sich nicht mehr ändern.")}</p></form>`}</div>`;
    if (focus && box.contains($(focus))) $(focus).focus({ preventScroll: true });
  }
  Review.show = () => { note = ""; why = ""; fresh = false; shown = null; draw(); load(); Check.load(Review.current); };
  Review.draw = draw;
  // Neues vom Speicher: nur neu vergleichen, wenn sich das Buch geändert hat
  Store.listeners.push(() => {
    if (!Review.current || busy || !shown || !book()) return;
    if (sig(book()) !== shown.sig) { shown.sig = sig(book()); fresh = true; load(); Check.load(Review.current, true); }
  });
  const count = () => { const l = real(shown.c); $("seen-count").textContent = T("{a} von {b} angesehen", { a: l.filter(e => seen.has(key(e))).length, b: l.length }); };
  $("review").addEventListener("change", e => {
    const id = e.target.dataset.seen;
    if (!id) return;
    const k = key(shown.c.list.find(x => x.id === id));
    if (e.target.checked) seen.add(k); else seen.delete(k);
    try { localStorage.setItem("docsi-seen", JSON.stringify([...seen].slice(-500))); } catch {}
    document.querySelector(`.dseen[data-for="${CSS.escape(id)}"]`).textContent = e.target.checked ? T("Angesehen") : "";
    count();
    if (!e.target.checked) return;
    // Abhaken klappt zu und geht zum nächsten
    const now = e.target.closest("details"), next = [...document.querySelectorAll("#review details.dtopic")].find(d => d.open && d !== now && now.compareDocumentPosition(d) & 4);
    now.open = false;
    (next || $("freeze-title")).scrollIntoView({ block: "start" });
    (next ? next.querySelector("summary") : $("freeze-title")).focus({ preventScroll: true });
  });
  $("review").addEventListener("input", e => { if (e.target.id === "freeze-note") note = e.target.value; if (e.target.id === "freeze-why") why = e.target.value; });
  $("review").addEventListener("click", e => {
    const id = e.target.closest("[data-go]")?.dataset.go;
    if (id) { const d = $("v-" + id); d.open = true; d.scrollIntoView(); d.querySelector("summary").focus({ preventScroll: true }); }
    if (e.target.id === "to-freeze") { $("freeze-form").scrollIntoView(); $("freeze-note").focus({ preventScroll: true }); }
  });
  $("review").addEventListener("submit", async e => {
    if (e.target.id !== "freeze-form") return;
    e.preventDefault();
    if (busy) return;
    const b = book();
    busy = true; error = ""; draw();
    try {
      const made = await Versions.freeze(b, note.trim(), shown.stand, why.trim());
      busy = false; shown = null;
      if (Review.current === b.id) location.hash = "release-" + made.id;
    } catch (x) {
      busy = false; Check.load(b.id, true); await load(); error = `${T("Kein Release erstellt.")} ${x?.text || ""}`; draw(); scrollTo(0, 0);
    }
  });
}

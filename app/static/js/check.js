/* Interne Prüfung eines Buchs auf der Seite #pruefen-<Buch>, vor dem Vergleich mit dem letzten Release (js/review.js zeichnet die Seite).
   Der Server findet die Punkte (app/check.py). Gelöst wird hier: im Text der Working Version, oder mit einer Begründung, die am Release steht. */
const Check = {};
{
  const { esc } = Docs, FIRST = 8;
  let data = null, bookId = "", ticket = 0, error = "", said = "", all = false;
  let run = null;             // { done, total } solange die KI Paare beurteilt
  let undo = null;            // { id, was, now } für den letzten Eingriff in einen Text
  const typing = new Map();   // Punkt -> angefangene Begründung
  const wait = new Set(), fixes = new Map(), errors = new Map();   // je Punkt: läuft gerade, Vorschlag der KI, Fehler
  const url = more => Store.url(`/books/${bookId}/check${more || ""}`);
  const NAME = {
    conflict: () => T("Widerspruch"), double: () => T("Doppelt"), similar: () => T("Ähnlich"), link: () => T("Defekter Link"), missing: () => T("Produktangabe fehlt"),
    expired: () => T("Datum abgelaufen"), open: () => T("Als offen markiert"), word: () => T("Uneinheitlicher Begriff"), comments: () => T("Offene Kommentare"), sheet: () => T("Offenes Delta-Sheet"), draft: () => T("Entwurf der KI, nicht geprüft"), task: () => T("Offene Aufgaben"), translation: () => T("Übersetzung nicht geprüft")
  };
  Check.open = () => (data?.points || []).filter(p => !p.reason);
  Check.ready = () => !!data;
  const redraw = () => Review.draw();
  const canEdit = () => Docs.books().find(b => b.id === bookId)?.level > 2;

  Check.load = async (id, keep) => {
    const mine = ++ticket;
    if (id !== bookId) { undo = null; said = ""; all = false; run = null; typing.clear(); fixes.clear(); errors.clear(); }
    if (!keep || id !== bookId) data = null;
    bookId = id; error = "";
    try { const found = await Api.json("GET", url()); if (mine !== ticket) return; data = found; }
    catch (e) { if (mine !== ticket) return; error = e?.text || T("Die Prüfung ist fehlgeschlagen."); }
    redraw();
  };

  // ---------- Anzeigen ----------
  const go = t => `<a href="#${esc(t.id)}">${esc(t.nr)} ${esc(t.title)}</a>`, quote = t => `<blockquote${T.doc}>${esc(Links.plain(Markdown.bare(t)))}</blockquote>`;
  const button = (p, what, label, more = "") => `<button type="button" id="k-${what}-${p.key}" data-do="${what}" data-key="${p.key}"${more}${wait.has(p.key) ? " disabled" : ""}>${label}</button>`;
  const lost = l => l?.length ? `<p class="bad">${T("Der Vorschlag lässt weg:")} ${l.map(x => `„${esc(x)}“`).join(", ")}</p>` : "";
  function body(p) {
    if (p.a) {
      const side = (s, t) => `<div><p>${go(t)}</p>${quote(t.text)}${canEdit() ? button(p, `keep-${s}`, T("Nur diese Fassung behalten"), ` aria-label="${esc(T("Nur die Fassung aus {a} {b} behalten", { a: t.nr, b: t.title }))}"`) : ""}</div>`;
      return `<div class="split">${side("a", p.a)}${side("b", p.b)}</div>${p.verdict ? `<p><b>${T("Einschätzung der KI:")}</b> ${esc(p.verdict.reason)}</p>` : ""}
        ${p.kind === "conflict" ? `<p>${T("Welche Fassung stimmt, weiß die KI nicht. Bitte entscheiden Sie.")}</p>` : ""}
        ${p.verdict?.text ? `<p>${T("Vorschlag für {a} {b}:", { a: esc(p.b.nr), b: esc(p.b.title) })}</p>${quote(p.verdict.text)}${lost(p.verdict.lost)}` : ""}`;
    }
    const fix = fixes.get(p.key);
    return (p.kind === "translation" ? `<p><a href="#uebersetzen-${esc(bookId)}">${Languages.WHAT[p.lang]}: ${p.count === 1 ? T("1 Text ist nicht geprüft") : T("{a} Texte sind nicht geprüft", { a: p.count })}</a>${p.missing ? `. ${T("{a} davon sind nicht übersetzt und stehen im Release auf Deutsch.", { a: p.missing })}` : ""}</p>` : p.kind === "task" ? `<p><a href="#eingang">${p.count === 1 ? T("1 Aufgabe im Eingang") : T("{a} Aufgaben im Eingang", { a: p.count })}</a></p>` : p.kind === "sheet" ? `<p><a href="#abgleich-${esc(p.sheet)}">${T("Delta-Sheet {a}", { a: esc(p.n) })}</a>: ${p.count === 1 ? T("1 offene Zeile") : T("{a} offene Zeilen", { a: p.count })}</p>`
      : `<p>${go(p)}${p.kind === "comments" ? `: ${p.count === 1 ? T("1 offener Kommentar") : T("{a} offene Kommentare", { a: p.count })}` : p.kind === "link" ? `: ${T("Das Ziel von „{a}“ gibt es in diesem Buch nicht.", { a: esc(p.label) })}`
        : p.kind === "word" ? `: ${T("Statt „{wrong}“ heißt es hier „{right}“.", { wrong: esc(p.what), right: esc(p.right) })}` : p.kind === "expired" ? `: ${T("Der Support endete am {a}.", { a: esc(p.day) })}`
        : p.kind === "missing" ? `: ${T("Der Abschnitt ist noch leer.")}` : ""}</p>`) + (p.text ? quote(p.text) : "") + (fix ? `<p>${T("Vorschlag der KI:")}</p>${quote(fix.text)}${lost(fix.lost)}` : "");
  }
  const actions = p => {
    if (!canEdit()) return "";
    const asks = typing.has(p.key);
    return `${errors.has(p.key) ? `<p class="bad" role="alert">${esc(errors.get(p.key))}</p>` : ""}<div class="cdo">
      ${p.verdict?.text || fixes.has(p.key) ? button(p, "take", T("Vorschlag übernehmen")) : ""}
      ${p.a && !p.verdict ? button(p, "judge", wait.has(p.key) ? T("KI prüft …") : T("Von der KI beurteilen lassen")) : ""}
      ${p.kind === "word" && !fixes.has(p.key) ? button(p, "fix", wait.has(p.key) ? T("KI schreibt …") : T("Vorschlag der KI")) : ""}
      ${p.kind === "link" ? button(p, "unlink", T("Link entfernen, Text behalten")) : ""}
      ${button(p, "leave", T("So lassen"), ` aria-expanded="${asks}"`)}</div>
      ${asks ? `<form class="cwhy" data-key="${p.key}"><label for="k-why-${p.key}">${T("Warum bleibt das so? Die Begründung steht am Release.")}</label><div><input id="k-why-${p.key}" maxlength="500" required autocomplete="off" value="${esc(typing.get(p.key))}"><button type="submit" class="go">${T("Speichern")}</button></div></form>` : ""}`;
  };
  const point = p => `<li class="cpoint"><h3>${NAME[p.kind]()}</h3>${body(p)}${actions(p)}</li>`;
  const places = l => l.map(t => `<li>${go(t)}${t.count ? `: ${t.count === 1 ? T("1 Absatz") : T("{a} Absätze", { a: t.count })}` : ""}</li>`).join("");
  const fold = (id, title, text, list) => `<details class="cfold" id="${id}"><summary>${title}</summary>${text ? `<p>${text}</p>` : ""}<ul>${list}</ul></details>`;

  Check.html = b => {
    const head = `<section class="check" aria-labelledby="check-title"><h2 id="check-title" tabindex="-1">${T("Interne Prüfung")}</h2>`;
    if (!data) return `${head}<p role="${error ? "alert" : "status"}">${error ? `${esc(error)} <button type="button" id="k-again" data-do="again">${T("Erneut versuchen")}</button>` : T("Das ganze Buch wird geprüft …")}</p></section>`;
    const open = Check.open(), settled = data.points.filter(p => p.reason), pairs = open.filter(p => p.a && !p.verdict), { empty, style } = data.hints;
    const short = canEdit() ? Abbr.suggest([b], Object.values(Store.data.terms)).length : 0;
    return `${head}
      <p class="intro" id="check-status" role="status">${said ? `${esc(said)} ` : ""}${open.length ? (open.length === 1 ? T("1 Punkt ist offen.") : T("{a} Punkte sind offen.", { a: open.length })) : T("Kein Punkt ist offen.")}</p>
      ${undo ? `<p><button type="button" id="k-undo" data-do="undo">${T("Letzte Änderung zurücknehmen")}</button></p>` : ""}
      ${run ? `<p role="status">${T("Die KI beurteilt Paar {a} von {b}.", { a: run.done + 1, b: run.total })} <button type="button" id="k-stop" data-do="stop">${T("Anhalten")}</button></p>`
        : canEdit() && pairs.length > 1 ? `<p><button type="button" id="k-all" data-do="all">${T("Alle {a} ähnlichen Paare von der KI beurteilen lassen", { a: pairs.length })}</button></p>` : ""}
      ${open.length ? `<ul class="clist">${(all ? open : open.slice(0, FIRST)).map(point).join("")}</ul>` : ""}
      ${!all && open.length > FIRST ? `<p><button type="button" id="k-more" data-do="more">${T("Alle {a} Punkte zeigen", { a: open.length })}</button></p>` : ""}
      ${settled.length ? fold("c-settled", T("Bleibt so, mit Begründung ({a})", { a: settled.length }), "", settled.map(p => `<li>${NAME[p.kind]()}: ${p.kind === "sheet" ? T("Delta-Sheet {a}", { a: esc(p.n) }) : p.kind === "task" ? T("{a} Aufgaben im Eingang", { a: p.count }) : p.kind === "translation" ? Languages.WHAT[p.lang] : go(p.b || p)}. ${esc(p.reason)} ${canEdit() ? button(p, "reopen", T("Wieder öffnen")) : ""}</li>`).join("")) : ""}
      ${empty.length ? fold("c-empty", T("Leere Abschnitte ({a})", { a: empty.length }), T("Nur ein Hinweis, keine Begründung nötig."), places(empty)) : ""}
      ${style.length ? fold("c-style", T("Klarer schreiben ({a})", { a: style.length }), T("Nur ein Hinweis. Beim Bearbeiten des Abschnitts zeigt die Schreibhilfe, was auffällt."), places(style)) : ""}
      ${short ? `<p class="was">${short === 1 ? T("1 Abkürzung ist nicht erklärt.") : T("{a} Abkürzungen sind nicht erklärt.", { a: short })} ${T("Die Liste steht auf der Seite „Wortliste“.")}</p>` : ""}
      ${data.meaning === "ok" ? "" : `<p class="was">${data.meaning === "big" ? T("Das Buch ist sehr groß. Verglichen wurden nur die Wörter, nicht die Bedeutung.") : T("Ohne Embedding-Modell vergleicht die Prüfung nur die Wörter, nicht die Bedeutung.")}</p>`}</section>`;
  };
  // Am Release, für alle, die auch die Working Version lesen dürfen
  Check.left = r => r.points?.length ? `<details class="cfold"><summary>${T("Offene Punkte bei der Prüfung ({a})", { a: r.points.length })}</summary><ul>${r.points.map(p => `<li>${NAME[p.kind]?.() || ""}${p.id ? `: ${esc(p.nr)} ${esc(p.title)}` : ""}${p.other ? ` ${T("und")} ${esc(p.other.nr)} ${esc(p.other.title)}` : ""}. ${esc(p.reason)}</li>`).join("")}</ul></details>` : "";

  // ---------- Lösen ----------
  const find = key => data?.points.find(p => p.key === key);
  const title = () => requestAnimationFrame(() => document.getElementById("check-title")?.focus({ preventScroll: true }));
  // Ersetzt genau einen Absatz. Steht er nicht mehr oder mehrfach so da, bleibt der Text, wie er ist
  async function change(id, was, now, message) {
    const e = Store.data.edits[id], text = e?.text || "", at = text.indexOf(was);
    if (at < 0 || text.indexOf(was, at + 1) >= 0) throw { text: T("Diese Stelle hat sich inzwischen geändert oder steht mehrfach da. Bitte dort von Hand ändern.") };
    const next = text.slice(0, at) + now + text.slice(at + was.length);
    Store.put("edits", id, { ...e, text: next, who: Team.who, at: new Date().toISOString() });
    await Store.flush();
    undo = { id, was: text, now: next }; said = message;
    await Check.load(bookId, true);
    title();
  }
  async function judge(p) {
    const book = bookId, v = await Api.json("POST", url(`/${p.key}/verdict`));
    if (book !== bookId || !data) return;
    p.verdict = v; p.kind = v.verdict;
    if (v.verdict === "related") data.points = data.points.filter(x => x !== p);
  }
  async function judgeAll() {
    const todo = Check.open().filter(p => p.a && !p.verdict), mine = run = { done: 0, total: todo.length };
    try { for (const p of todo) { if (run !== mine) return; if (find(p.key)) await judge(p); mine.done++; if (run === mine) redraw(); } said = T("Die KI ist fertig. Paare, die nur ähnlich klingen, stehen nicht mehr hier."); }
    catch (e) { if (run === mine) said = e?.text || T("Die KI hat nicht geantwortet."); }
    if (run === mine) { run = null; redraw(); if (document.activeElement === document.body) title(); }
  }
  const DO = {
    again: () => Check.load(bookId).then(title), more: () => { all = true; redraw(); }, all: () => { judgeAll(); redraw(); document.getElementById("k-stop")?.focus(); }, stop: () => { run = null; redraw(); title(); },
    async undo() {
      const { id, was, now } = undo;
      if (Store.data.edits[id]?.text !== now) { undo = null; said = T("Der Abschnitt wurde seitdem geändert. Zurücknehmen geht nicht mehr."); redraw(); title(); return; }
      await change(id, now, was, T("Zurückgenommen."));
      undo = null; redraw(); title();
    },
    leave: p => { if (typing.has(p.key)) typing.delete(p.key); else typing.set(p.key, ""); redraw(); document.getElementById(`k-why-${p.key}`)?.focus(); },
    judge, fix: async p => { fixes.set(p.key, await Api.json("POST", Store.url(`/topics/${p.id}/rephrase`), { own: p.text })); },
    unlink: p => change(p.id, p.text, p.text.replace(p.what, p.label), T("Link entfernt.")),
    take: p => p.a ? change(p.b.id, p.b.text, p.verdict.text, T("Vorschlag übernommen.")) : change(p.id, p.text, fixes.get(p.key).text, T("Vorschlag übernommen.")),
    reopen: async p => { await Api.json("PUT", url(`/${p.key}`), { reason: "" }); p.reason = ""; redraw(); title(); }
  };
  // Die andere Stelle verweist danach auf die, die bleibt. Im selben Abschnitt fällt sie nur weg
  const keep = (p, stays, goes) => change(goes.id, goes.text, stays.id === goes.id ? "" : T.german("Siehe {a}.", { a: `[${stays.title.replace(/[[\]]/g, "")}](#${stays.id})` }), T("Eine Fassung bleibt, die andere Stelle verweist darauf."));
  DO["keep-a"] = p => keep(p, p.a, p.b); DO["keep-b"] = p => keep(p, p.b, p.a);

  const box = document.getElementById("review");
  box.addEventListener("click", async e => {
    const b = e.target.closest("[data-do]");
    if (!b || !box.contains(b)) return;
    const { do: what, key } = b.dataset, p = key && find(key), quick = ["leave", "more", "all", "stop"].includes(what);
    if (key && !p) return;
    if (quick) return DO[what](p);
    if (wait.has(key || what)) return;
    wait.add(key || what); errors.delete(key); if (key) redraw();
    try { await DO[what](p); } catch (x) { if (key) errors.set(key, x?.text || T("Das hat nicht geklappt.")); else said = x?.text || T("Das hat nicht geklappt."); }
    wait.delete(key || what); redraw();
    if (!box.contains(document.activeElement)) (document.getElementById(`k-take-${key}`) || document.getElementById(`k-leave-${key}`) || document.getElementById("check-title"))?.focus({ preventScroll: true });
  });
  box.addEventListener("input", e => { const f = e.target.closest(".cwhy"); if (f) typing.set(f.dataset.key, e.target.value); });
  box.addEventListener("submit", async e => {
    const key = e.target.closest(".cwhy")?.dataset.key, p = key && find(key);
    if (!p) return;
    e.preventDefault();
    const reason = typing.get(key).trim();
    if (!reason) return;
    try { await Api.json("PUT", url(`/${key}`), { reason }); p.reason = reason; typing.delete(key); errors.delete(key); said = T("Begründung gespeichert."); redraw(); title(); }
    catch (x) { errors.set(key, x?.text || T("Das hat nicht geklappt.")); redraw(); }
  });
}

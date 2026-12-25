/* Initial befüllen, Adresse #befuellen-<Buch>: Die KI schreibt leere Abschnitte aus der vollständigen Dokumentation (app/fill.py).
   Was sie schreibt, steht als Entwurf im Buch, bis es jemand geprüft hat. Den Hinweis dazu zeichnet Drafts am Abschnitt. */
const Fill = {
  current: null, parse: hash => /^befuellen-([\w-]+)$/.exec(hash)?.[1] || null,
  // Angeboten wird es, solange etwas leer ist und das Konto die Quelle lesen darf
  offer: b => b.id !== "kern" && b.level > 2 && Store.level("kern") > 1 && Links.topics(b).some(t => !t.text.length && !t.tables)
};
const Drafts = {};
{
  const { $, esc, bookIcon } = Book, box = $("fill-body");
  let data = null, picked = new Set(), timer, html = "", ticket = 0;
  const say = (text, bad) => { $("fill-state").textContent = text; $("fill-state").classList.toggle("bad", !!bad); };
  const url = () => Store.url(`/books/${Fill.current}/fill`);
  const STATUS = t => t.status === "waiting" ? T("wird geschrieben") : t.status === "done" && !t.empty ? T("Entwurf steht im Buch") : t.status === "nothing" && t.empty ? T("dazu steht nichts in der Quelle") : t.status === "failed" && t.empty ? esc(T.said(t.note)) : t.empty ? T("leer") : T("hat schon Text");
  function draw() {
    const b = Docs.books().find(b => b.id === Fill.current);
    if (!b) return;
    const list = data?.topics || [], free = list.filter(t => t.empty && t.status !== "waiting"), done = list.filter(t => t.status === "done" && !t.empty).length;
    const next = `<p class="from">${bookIcon(b)}<span${T.doc}>${esc(b.title)}</span></p><h1 id="fill-title" tabindex="-1">${T("Initial befüllen")}</h1>
      <p class="intro">${T("Die KI schreibt die gewählten Abschnitte einmal aus der vollständigen Dokumentation, passend zur Beschreibung der Zielgruppe. Vorhandener Text bleibt immer, wie er ist.")}</p>
      ${!data ? `<p>${T("Wird geladen …")}</p>` : `<p>${data.source ? T("Quelle: {n} Abschnitte der vollständigen Dokumentation mit Text.", { n: data.source }) : T("In der vollständigen Dokumentation steht noch kein Text. Daraus kann die KI nichts schreiben.")}</p>
      ${data.running ? `<p class="box" role="status">${T("Die KI schreibt, noch {n} Abschnitte. Das kann einige Minuten je Abschnitt dauern. Sie können die Seite verlassen.", { n: data.running })} <button type="button" class="link" id="fill-stop" data-act="stop">${T("Anhalten")}</button></p>` : ""}
      ${done ? `<p>${T("Entwürfe im Buch: {n}. Bitte lesen und am Abschnitt als geprüft markieren.", { n: done })}</p>` : ""}
      <form id="fill-form"><fieldset class="flist"><legend>${T("Abschnitte")}</legend>${list.map(t => `<div class="level${t.nr.includes(".") ? 2 : 1}">${t.empty && t.status !== "waiting"
        ? `<label><input type="checkbox" id="fill-${t.id}" value="${t.id}"${picked.has(t.id) ? " checked" : ""}><span${T.doc}>${esc(t.nr)} ${esc(t.title)}</span></label>` : `<a href="#${t.id}"${T.doc}>${esc(t.nr)} ${esc(t.title)}</a>`}<span class="meta">${STATUS(t)}</span></div>`).join("")}</fieldset>
      ${free.length && data.source ? `<p class="acts"><button type="submit" class="add" id="fill-go"${picked.size ? "" : " disabled"}>${T("{n} Abschnitte schreiben lassen", { n: picked.size })}</button></p>` : ""}</form>`}`;
    const at = box.contains(document.activeElement) && document.activeElement.id;
    if (next === html && box.firstChild) return;
    box.innerHTML = html = next;
    if (at && document.activeElement.id !== at) ($(at) || $("fill-title")).focus({ preventScroll: true });
  }
  async function load(first) {
    clearTimeout(timer);
    const mine = ++ticket;
    if (S.view !== "fill") return;
    try {
      const found = await Api.json("GET", url());
      if (mine !== ticket) return;
      if (data && found.running < data.running) Store.poll();
      data = found;
      if (first) picked = new Set(data.topics.filter(t => t.chosen && t.status !== "nothing").map(t => t.id));
      for (const t of data.topics) if (!t.empty || t.status === "waiting") picked.delete(t.id);
      draw();
    } catch (e) { say(e.text, true); }
    timer = setTimeout(load, data?.running ? 3000 : 30000);
  }
  Fill.show = () => { data = null; say(""); draw(); return load(true); };
  box.addEventListener("change", e => { if (e.target.value) { picked[e.target.checked ? "add" : "delete"](e.target.value); draw(); } });
  box.addEventListener("submit", async e => {
    e.preventDefault();
    try { await Store.flush(); await Api.send("POST", url(), { topics: data.topics.filter(t => picked.has(t.id)).map(t => t.id) }); picked = new Set(); await load(); say(T("Der Auftrag läuft.")); $("fill-title").focus({ preventScroll: true }); }
    catch (x) { say(x.text, true); }
  });
  box.addEventListener("click", async e => {
    if (e.target.dataset.act !== "stop") return;
    try { await Api.send("DELETE", url()); await load(); say(T("Angehalten. Was schon geschrieben ist, bleibt als Entwurf.")); $("fill-title").focus({ preventScroll: true }); } catch (x) { say(x.text, true); }
  });

  // ---------- Hinweise am Abschnitt ----------
  Drafts.of = id => [Store.project?.drafts?.[id], Object.values(Store.project?.tasks || {}).map(n => n[id] || 0).reduce((a, b) => a + b, 0)];
  Drafts.html = t => {
    const [d, n] = Drafts.of(t.id), can = d && Store.canEdit(find(t.id));
    return (d ? `<div class="box draft"><p><b>${T("Entwurf der KI, noch nicht geprüft.")}</b> ${d.sources.length ? `${T("Quellen:")} ${d.sources.map(s => `<a href="#${esc(s.id)}"${T.doc}>${esc(s.nr)} ${esc(s.title)}</a>`).join(", ")}.` : ""} ${esc(T.said(d.note))}</p>${can ? `<p><button type="button" class="link" id="checked-${esc(t.id)}" data-checked="${esc(t.id)}">${T("Als geprüft markieren")}</button></p>` : ""}</div>` : "")
      + (n ? `<p class="edited"><a href="#eingang">${n === 1 ? T("1 offene Aufgabe zu diesem Abschnitt") : T("{n} offene Aufgaben zu diesem Abschnitt", { n })}</a></p>` : "");
  };
  const find = id => Docs.books().find(b => Links.topics(b).some(t => t.id === id))?.id;
  $("chapter").addEventListener("click", async e => {
    const id = e.target.dataset.checked;
    if (!id) return;
    e.target.disabled = true;
    try { await Store.flush(); await Api.send("PUT", Store.url(`/topics/${id}/checked`)); await Store.poll(); } catch (x) { Store.error = x.text; Store.emit(); }
    ($(id) || $("title"))?.focus({ preventScroll: true });
  });
}

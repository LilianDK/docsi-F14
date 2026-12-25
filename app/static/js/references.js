/* Verweise auf Besprechungen neben den Stellen, die sie betreffen. Nur in der Working Version beim Lesen, nie in Releases:
   Der Server liefert sie getrennt vom Buch, und hier kommen sie erst nach dem Zeichnen dazu. */
const References = { list: [], inbox: null };
{
  const $ = id => document.getElementById(id), esc = Links.esc, WAIT = 15000;
  const KINDS = References.KINDS = { decision: T("Entscheidung"), requirement: T("Anforderung"), risk: T("Risiko"), assumption: T("Annahme"), issue: T("Problem") };
  const day = References.day = d => d ? new Date(d + "T12:00").toLocaleDateString(T.locale, { dateStyle: "medium" }) : "";
  References.from = r => `${r.meeting ? `„${r.meeting}“` : T("einer Besprechung")}${r.date ? `, ${day(r.date)}` : ""}`;
  // Was man von einer Stelle liest, ohne Auszeichnung und Leerraum
  const flat = s => Links.plain(Markdown.bare(s)).replace(/^\s*(?:[-*•]|\d+[.)]|#{1,6})\s+/gm, "").replace(/`{3,}/g, "").replace(/\s+/g, "");
  let project = null, asked = 0, seen = "", open = new Set();

  // Das Element im Kapitel, hinter das der Hinweis gehört. Steht die Stelle nicht mehr so da, ans Ende des Abschnitts
  function place(content, r) {
    const want = r.kind === "table" ? r.text.replace(/\s*\|\s*/g, "\0").replace(/[^\S\0]+/g, "") : r.kind === "code" ? r.text.split("\n").filter(l => !/^\s*(`{3,}|~{3,})/.test(l)).join("").replace(/\s+/g, "") : flat(r.text.split("\n").find(l => flat(l)) || "");
    const found = [...content.querySelectorAll(r.kind === "table" ? "tr" : "p.text, li, pre, h3")].find(el => {
      const has = r.kind === "table" ? [...el.cells].map(c => c.innerText.replace(/\s+/g, "")).join("\0") : el.textContent.replace(/\s+/g, "");
      return r.kind === "table" ? has === want : want && (r.kind === "code" ? has : has.slice(0, want.length + 1)).includes(want);
    });
    let at = found;
    while (at && at.parentElement !== content) at = at.parentElement;
    return at || content.lastElementChild;
  }
  const card = r => `<summary>${r.status === "found" ? `${r.sure ? T("Widerspruch") : T("Möglicher Widerspruch")} ${T("zu:")} ` : ""}${T("{a} aus {b}", { a: KINDS[r.term], b: esc(References.from(r)) })}</summary>
    <div>${esc(r.says)}</div>${r.kind === "table" ? `<div class="edited">${T("Betrifft die Zeile: {a}", { a: esc(r.text) })}</div>` : ""}
    <div class="acts">${References.inbox ? `<a class="link" href="#eingang" data-entry="${r.entry}">${r.status === "found" ? T("Im Eingang prüfen") : T("Im Eingang ansehen")}</a>` : ""}${r.status === "confirmed" && r.can ? `<button type="button" class="link" data-ref="${r.id}">${T("Verweis entfernen")}</button>` : ""}</div>`;

  const watch = new MutationObserver(() => draw());
  function draw() {
    watch.disconnect();
    for (const el of $("chapter").querySelectorAll(".meet")) el.remove();
    if (S.view === "docs" && !S.editing && !Docs.book()?.language) for (const topic of $("chapter").querySelectorAll(".topic")) {
      const content = topic.querySelector(".content"), last = new Map();
      for (const r of References.list.filter(r => r.topic === topic.dataset.topic)) {
        const at = place(content, r), el = document.createElement("details");
        el.className = `meet${r.status === "found" ? " open" : ""}`; el.dataset.id = r.id; el.open = open.has(r.id); el.innerHTML = card(r);
        el.addEventListener("toggle", () => open[el.open ? "add" : "delete"](r.id));
        (last.get(at) || at).after(el); last.set(at, el);
      }
    }
    watch.observe($("chapter"), { childList: true });
  }
  function nav() {
    const { inbox } = References, a = $("nav-inbox"), tasks = Tasks.count(), open = tasks + (inbox?.open || 0);
    a.hidden = !inbox?.use && !tasks && S.view !== "inbox";
    a.innerHTML = `${T("Eingang")}${open ? ` <span class="badge" title="${T("Offene Aufgaben und Ergebnisse")}" aria-label="${T("{a} offen", { a: open })}">${open}</span>` : ""}`;
  }
  References.load = async () => {
    if (!Store.project || !Store.books.length) return;
    const id = Store.project.id;
    asked = Date.now(); project = id;
    let found;
    try { found = await Api.json("GET", `projects/${id}/references`); } catch { return; }   // ein Hinweis fehlt dann eben, Lesen geht vor
    if (Store.project?.id !== id || JSON.stringify(found) === seen) return;
    seen = JSON.stringify(found);
    References.list = found.refs; References.inbox = found.inbox;
    nav(); draw();
  };
  const maybe = () => { if (!document.hidden && Store.me && (Store.project?.id !== project || Date.now() - asked > WAIT)) References.load(); };
  Store.listeners.push(maybe, nav); setInterval(maybe, WAIT);
  $("chapter").addEventListener("click", async e => {
    const { ref, entry } = e.target.dataset;
    if (entry) Inbox.goal = entry;
    if (!ref) return;
    try { await Api.send("PATCH", Store.url(`/references/${ref}`), { status: "dropped" }); } catch (e) { Store.error = e.text; Store.emit(); return; }
    await References.load(); $("title")?.focus({ preventScroll: true });
  });
  watch.observe($("chapter"), { childList: true });
}

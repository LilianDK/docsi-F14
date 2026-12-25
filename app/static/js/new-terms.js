/* Neue Begriffe im Eingang: Wörter, die in der Dokumentation öfter vorkommen und im Begriffsmodell fehlen. Aufnehmen, zuordnen oder ignorieren. */
const NewTerms = {};
{
  const { $, esc } = Book, box = $("new-terms"), FEW = 8;
  let data = null, form = null, every = false;   // form: { id, what: add|join }
  const say = (text, bad) => { $("inbox-state").textContent = text; $("inbox-state").classList.toggle("bad", !!bad); };
  const act = (what, label, word) => `<button type="button" class="link" data-act="${what}" aria-label="${esc(`${word}: ${label}`)}">${label}</button>`;
  const pick = (id, list, chosen) => `<select id="${id}" required><option value="">${T("Bitte wählen")}</option>${list.map(x => `<option value="${esc(x.id)}"${x.id === chosen ? " selected" : ""}>${esc(x.name)}</option>`).join("")}</select>`;
  const same = t => data.concepts.find(c => c.id === t.same);
  const add = t => `<form class="take" data-form="add"><label>${T("Begriff")}<input id="term-name" maxlength="80" required value="${esc(t.word)}"></label>
    <label>${T("Art")}${pick("term-kind", data.kinds, t.kind)}</label><label>${T("Erklärung")}<textarea id="term-note" rows="2" maxlength="600">${esc(t.note)}</textarea></label>
    ${t.note ? `<p class="edited">${T("Vorschlag der KI. Bitte prüfen.")}</p>` : ""}<p class="acts"><button type="submit" class="add">${T("Aufnehmen")}</button><button type="button" class="link" data-act="close">${T("Abbrechen")}</button></p></form>`;
  const join = t => `<form class="take" data-form="join"><label>${T("„{word}“ ist ein anderes Wort für", { word: esc(t.word) })}${pick("term-same", data.concepts, t.same)}</label>
    <p class="acts"><button type="submit" class="add">${T("Zuordnen")}</button><button type="button" class="link" data-act="close">${T("Abbrechen")}</button></p></form>`;
  const entry = t => `<li data-id="${t.id}" tabindex="-1"><h3>${esc(t.word)}</h3>
    ${t.note ? `<p${T.doc}>${esc(t.note)}</p>` : t.says ? `<p class="edited"${T.doc}>„${esc(t.says)}“</p>` : ""}${same(t) ? `<p>${T("Vielleicht dasselbe wie")} <b>${esc(same(t).name)}</b></p>` : ""}
    <p class="meta">${T("Steht in")} ${t.places.map(p => `<a href="#${esc(p.id)}" title="${esc(p.book)}"${T.doc}>${esc(p.nr)} ${esc(p.title)}</a>`).join(", ")}${t.more ? ` ${T("und {n} weiteren", { n: t.more })}` : ""}</p>
    ${form?.id === t.id ? (form.what === "add" ? add(t) : join(t)) : `<p class="acts">${same(t) ? act("join", T("Zuordnen"), t.word) + act("add", T("Als eigenen Begriff aufnehmen"), t.word) : act("add", T("Aufnehmen"), t.word) + (data.concepts.length ? act("join", T("Anderes Wort für …"), t.word) : "")}${act("ignore", T("Ignorieren"), t.word)}</p>`}</li>`;
  function draw() {
    const list = data?.terms || [];
    box.innerHTML = !list.length ? "" : `<section><h2>${T("Neue Begriffe")}: ${list.length}</h2>
      <p>${T("Diese Wörter kommen in der Dokumentation öfter vor und fehlen im Begriffsmodell. Ignorierte kommen nicht wieder.")}</p>
      <ul class="newterms">${(every ? list : list.slice(0, FEW)).map(entry).join("")}</ul>
      <p class="acts">${list.length > FEW && !every ? `<button type="button" class="link" data-act="every">${T("Alle {n} zeigen", { n: list.length })}</button>` : ""}<button type="button" class="link" data-act="none">${T("Alle angezeigten ignorieren")}</button></p></section>`;
  }
  async function load() { try { data = await Api.json("GET", Store.url("/new-terms")); draw(); } catch (e) { say(e.text, true); } }
  NewTerms.show = () => { form = null; every = false; return load(); };
  // Im Hintergrund nachladen, solange hier niemand arbeitet
  NewTerms.refresh = () => { if (data && !form && !box.contains(document.activeElement)) load(); };
  // Danach steht der Fokus beim nächsten Wort
  async function send(path, body, done, id) {
    const at = data.terms.findIndex(t => t.id === id);
    try { await Api.send("POST", Store.url(`/new-terms/${path}`), body); } catch (e) { return say(e.text, true); }
    form = null; await Promise.all([load(), References.load()]); say(done);
    const next = data.terms[Math.min(Math.max(at, 0), data.terms.length - 1)];
    (next && box.querySelector(`[data-id="${next.id}"]`) || $("inbox-state").nextElementSibling)?.focus({ preventScroll: true });
  }
  box.addEventListener("click", e => {
    const what = e.target.closest("[data-act]")?.dataset.act, id = e.target.closest("[data-id]")?.dataset.id;
    if (!what) return;
    if (what === "every") { every = true; const first = data.terms[FEW].id; draw(); return box.querySelector(`[data-id="${first}"]`).focus(); }
    if (what === "none") return send("ignore", { ids: (every ? data.terms : data.terms.slice(0, FEW)).map(t => t.id) }, T("Ignoriert."));
    if (what === "ignore") return send("ignore", { ids: [id] }, T("Ignoriert."), id);
    form = what === "close" ? null : { id, what }; draw();
    box.querySelector(`[data-id="${id}"] :is(input, select, button)`)?.focus();
  });
  box.addEventListener("submit", e => {
    e.preventDefault();
    const { id } = form;
    if (form.what === "add") send(`${id}/add`, { name: $("term-name").value, kind: $("term-kind").value, note: $("term-note").value }, T("Steht jetzt im Begriffsmodell."), id);
    else send(`${id}/join`, { concept: $("term-same").value }, T("Zugeordnet."), id);
  });
}

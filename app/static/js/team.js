/* Wer schreibt gerade? Das angemeldete Konto mit seinem Tier aus design/zeichnungen.js. In der Kopfzeile steht nur das eigene Tier, ein Klick darauf zeigt die anderen zum Wechseln, für alle sichtbar. */
const Team = {
  get who() { return Store.me?.id; },
  icon(id) { const t = TEAM.find(t => t.id === Store.people[id]?.animal); return t ? Pixel.svg(t.px, t.pal) : ""; },
  name: id => Store.people[id]?.name || T("Unbekannt")
};
{
  const el = document.getElementById("team"), own = document.getElementById("me");
  let shown = "";
  Team.draw = () => {
    const me = Store.me;
    if (!me) return;
    if (Store.people[me.id]) Store.people[me.id] = { name: me.name, animal: me.animal };
    const html = TEAM.map(t => `<button type="button" id="team-${t.id}" data-id="${t.id}" aria-pressed="${t.id === me.animal}" title="${T("Als {a} schreiben", { a: T(t.name) })}">${Pixel.svg(t.px, t.pal)}<span>${t.id === me.animal ? Links.esc(me.name) : T(t.name)}</span></button>`).join("");
    if (html === shown) return;
    const focus = document.activeElement?.id;
    el.innerHTML = shown = html;
    const t = TEAM.find(t => t.id === me.animal) || TEAM[0];
    own.innerHTML = Pixel.svg(t.px, t.pal); own.title = T("{a}, Tier wechseln", { a: me.name }); own.setAttribute("aria-label", own.title);
    if (focus?.startsWith("team-")) document.getElementById(focus)?.focus({ preventScroll: true });
  };
  el.addEventListener("click", async e => {
    const b = e.target.closest("button"), old = Store.me.animal;
    if (!b || b.dataset.id === old) return;
    Store.me.animal = b.dataset.id; Store.emit();
    try { await Api.send("PATCH", "me", { animal: b.dataset.id }); } catch { Store.me.animal = old; Store.emit(); }
  });
  Store.listeners.push(Team.draw);
}

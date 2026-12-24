/* Wer schreibt gerade? Das angemeldete Konto mit seinem Tier aus design/zeichnungen.js. Ein Klick wechselt das Tier, für alle sichtbar. */
const Team = {
  get who() { return Store.me?.id; },
  icon(id) { const t = TEAM.find(t => t.id === Store.people[id]?.animal); return t ? Pixel.svg(t.px, t.pal) : ""; },
  name: id => Store.people[id]?.name || "Unbekannt"
};
{
  const el = document.getElementById("team");
  let shown = "";
  Team.draw = () => {
    const me = Store.me;
    if (!me) return;
    if (Store.people[me.id]) Store.people[me.id] = { name: me.name, animal: me.animal };
    const html = TEAM.map(t => `<button type="button" id="team-${t.id}" data-id="${t.id}" aria-pressed="${t.id === me.animal}" title="Als ${t.name} schreiben">${Pixel.svg(t.px, t.pal)}<span>${t.id === me.animal ? Links.esc(me.name) : t.name}</span></button>`).join("");
    if (html === shown) return;
    const focus = document.activeElement?.id;
    el.innerHTML = shown = html;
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

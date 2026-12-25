/* Menüpunkt „Zielgruppen“ (nur Administratoren): anlegen, beschreiben, entfernen. Die Beschreibung geht in den Prompt der KI ein. */
const Users = {
  get list() { return Object.entries(Store.data.audiences).filter(([, u]) => !u.removed).map(([id, u]) => ({ id, ...u })).sort((a, b) => a.order - b.order); }
};
{
  const $ = id => document.getElementById(id);
  let removed = null;
  const FORMS = { "": T("Dokumentation nach der Norm"), onepager: T("One-Pager, eine Seite"), sheet: T("Produktblatt, zwei bis vier Seiten") };
  const put = ({ name, desc, order, form }, id, more = {}, delay) => Store.put("audiences", id, { name, desc, order, form, ...more }, delay);

  // Zeilen bleiben stehen, damit beim Tippen nichts verloren geht, wenn andere etwas ändern
  function draw() {
    const list = Users.list, box = $("user-list");
    const rows = list.map(u => {
      let el = [...box.children].find(e => e.dataset.id === u.id);
      if (!el) {
        el = document.createElement("div");
        el.className = "user"; el.dataset.id = u.id;
        el.innerHTML = `<label>${T("Name")}<input maxlength="60" autocomplete="off" data-k="name"></label>
          <label>${T("Beschreibung")}<textarea rows="3" maxlength="2000" data-k="desc" placeholder="${T("Was macht diese Zielgruppe, was weiß sie schon, was braucht sie?")}"></textarea></label>
          <label>${T("Gliederung")}<select data-k="form">${Object.entries(FORMS).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select><small>${T("Beim Wechsel bleiben alle Texte gespeichert. Zu sehen sind die der gewählten Gliederung.")}</small></label>
          <button type="button">${T("Entfernen")}</button>`;
        for (const f of el.querySelectorAll("[data-k]")) f.id = f.dataset.k + "-" + u.id;
      }
      for (const f of el.querySelectorAll("[data-k]")) {
        if (f !== document.activeElement && f.value !== (u[f.dataset.k] || "")) f.value = u[f.dataset.k] || "";
        f.readOnly = !Store.canWrite(); if (f.tagName === "SELECT") f.disabled = !Store.canWrite();
      }
      el.querySelector("button").disabled = !Store.canWrite();
      return el;
    });
    if (rows.length !== box.children.length || rows.some((r, i) => r !== box.children[i])) {
      const focus = document.activeElement?.id;
      box.replaceChildren(...rows);
      if (focus && document.activeElement?.id !== focus) $(focus)?.focus();
    }
    $("user-add").disabled = $("user-flyer").disabled = !Store.canWrite();
    $("undo").hidden = !removed;
    if (removed) $("undo").firstChild.textContent = T("„{a}“ entfernt.", { a: removed.name || T("Ohne Namen") })+" ";
    $("prompt").textContent = list.map(u => `Zielgruppe: ${u.name.trim() || "Ohne Namen"}\nBeschreibung: ${u.desc.trim() || "fehlt noch"}`).join("\n\n") || T("Noch keine Zielgruppe angelegt.");
    $("user-state").textContent = Store.status();
  }
  const byEl = el => Users.list.find(u => u.id === el.closest(".user").dataset.id);

  $("user-list").addEventListener("input", e => {
    const u = byEl(e.target);
    if (!u) return;
    put({ ...u, [e.target.dataset.k]: e.target.value }, u.id, {}, 600);
    draw();
  });
  $("user-list").addEventListener("click", e => {
    if (!e.target.closest("button")) return;
    removed = byEl(e.target);
    put(removed, removed.id, { removed: true });
    draw(); $("undo-btn").focus();
  });
  $("undo-btn").addEventListener("click", () => {
    const u = removed; removed = null;
    put(u, u.id);
    draw(); $("name-" + u.id).focus();
  });
  const add = u => { const id = "u" + Api.id(8); removed = null; put({ ...u, order: Date.now() }, id); draw(); $("name-" + id).focus(); };
  $("user-add").addEventListener("click", () => add({ name: "", desc: "", form: "" }));
  $("user-flyer").addEventListener("click", () => add({ name: "Interessenten", form: "onepager", desc: "Überlegt, ob die Software passt, und entscheidet oder empfiehlt sie. Kennt das eigene Problem, aber nicht das Produkt und nicht seine Technik. Hat wenig Zeit und will zuerst den Nutzen sehen, dann Belege, Eckdaten und den nächsten Schritt." }));
  Store.listeners.push(draw);
  draw();
}

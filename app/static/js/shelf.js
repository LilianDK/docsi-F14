/* Linke Leiste ein- und ausklappen, mit dem Knopf oben oder Strg+M. Strg+B gehört dem fetten Text. Eingeklappt bleiben die Bücher als Symbole.
   Am Handy steht nur eine Zeile oben, ausgeklappt legt sich die Leiste über die Seite. */
{
  const root = document.documentElement, btn = document.getElementById("shelf-fold"), phone = matchMedia("(max-width: 640px)");
  let off = false;
  try { off = localStorage.getItem("docsi-shelf") === "zu"; } catch {}
  function set(closed, keep) {
    root.classList.toggle("shelf-off", closed);
    btn.setAttribute("aria-expanded", !closed);
    btn.setAttribute("aria-label", closed ? T("Menü ausklappen") : T("Menü einklappen"));
    btn.title = `${closed ? T("Menü ausklappen") : T("Menü einklappen")} ${T("(Strg+M)")}`;
    btn.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${phone.matches ? closed ? "M4 7h16M4 12h16M4 17h16" : "m6 6 12 12M18 6 6 18" : closed ? "m9 6 6 6-6 6" : "m15 6-6 6 6 6"}"/></svg>`;
    if (keep && !phone.matches) { off = closed; try { localStorage.setItem("docsi-shelf", closed ? "zu" : "auf"); } catch {} }
    dispatchEvent(new Event("resize"));   // Kommentare und Hinweise neu ausrichten
  }
  const closed = () => root.classList.contains("shelf-off"), start = () => set(phone.matches || off);
  btn.addEventListener("click", () => set(!closed(), true));
  phone.addEventListener("change", start);
  addEventListener("keydown", e => {
    if (e.key === "Escape" && phone.matches && !closed()) { set(true); btn.focus(); }
    if (e.key.toLowerCase() !== "m" || !e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || e.target.closest?.("dialog")) return;
    e.preventDefault(); set(!closed(), true);
  });
  addEventListener("hashchange", () => { if (phone.matches) set(true); });
  document.querySelector(".sidebar").addEventListener("click", e => { if (e.target === e.currentTarget && phone.matches) set(true); });
  // Eingeklappt führt ein Buch-Symbol gleich zum Buch
  document.getElementById("books").addEventListener("click", e => {
    const b = e.target.closest(".book");
    if (!b || !closed()) return;
    e.stopImmediatePropagation(); location.hash = Docs.books().find(x => x.id === b.dataset.id).chapters[0].id;
  });
  start();
}

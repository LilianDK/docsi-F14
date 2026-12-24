/* Aufklappfelder in der Kopfzeile: „Mehr“ und das eigene Tier. Ein Klick daneben, Escape oder eine Wahl schließt sie. */
const Menu = {
  panel: btn => document.getElementById(btn.getAttribute("aria-controls")),
  set(btn, on) {
    for (const b of document.querySelectorAll(".topbar [aria-controls]")) {
      b.setAttribute("aria-expanded", on && b === btn);
      Menu.panel(b).hidden = !(on && b === btn);
    }
  }
};
{
  const bar = document.querySelector(".topbar"), openOne = () => bar.querySelector('[aria-expanded="true"]');
  bar.addEventListener("click", e => {
    const b = e.target.closest("[aria-controls]");
    if (b) Menu.set(b, b !== openOne());
    // Der Weg des Klicks gilt auch, wenn die Wahl das Feld schon neu gezeichnet hat
    const pick = e.composedPath().find(x => x.matches?.("a, button")), o = openOne();
    if (b || !o || !pick) return;
    Menu.set(o, false);
    if (!pick.matches("a, #freeze")) o.focus({ preventScroll: true });
  });
  bar.addEventListener("keydown", e => {
    const o = openOne();
    if (!o) return;
    if (e.key === "Escape") { e.stopPropagation(); Menu.set(o, false); o.focus(); }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const all = [...Menu.panel(o).querySelectorAll("a, button")].filter(x => !x.hidden && !x.disabled), i = all.indexOf(document.activeElement);
      e.preventDefault(); all.at((i + (e.key === "ArrowDown" ? 1 : i < 0 ? 0 : -1)) % all.length)?.focus();
    }
  });
  bar.addEventListener("focusout", e => { if (openOne() && e.relatedTarget && !bar.contains(e.relatedTarget)) Menu.set(null, false); });
  document.addEventListener("pointerdown", e => { if (openOne() && !e.target.closest(".drop")) Menu.set(null, false); });
}

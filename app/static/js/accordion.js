// Aufklappbare Abschnitte. Der Zustand wird im Browser gemerkt.
import { settings } from "./dom.js";

function setOpen(el, open) {
  el.querySelector(".acc-head").setAttribute("aria-expanded", String(open));
  el.querySelector(".acc-body").hidden = !open;
}

export function initAccordion() {
  const saved = settings.get("acc", {});
  document.querySelectorAll(".acc-item").forEach((el) => {
    const name = el.dataset.acc;
    if (name in saved) setOpen(el, saved[name]);
    el.querySelector(".acc-head").addEventListener("click", () => {
      const open = el.querySelector(".acc-body").hidden;
      setOpen(el, open);
      settings.set("acc", { ...settings.get("acc", {}), [name]: open });
    });
  });
}

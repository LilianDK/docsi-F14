/* Erklärung einer Abkürzung an ihrer Stelle im Text. Ohne die übrige App nutzbar, liegt deshalb auch in der Website aus einem Release (js/website.js). */
{
  // Erklärung bei Zeigen, Fokus und Antippen. Sie bleibt stehen, solange der Zeiger darauf liegt, und verschwindet mit Escape
  const tip = Object.assign(document.createElement("div"), { id: "abbr-tip", className: "abbr-tip", hidden: true });
  tip.setAttribute("aria-hidden", "true");   // Vorleseprogramme lesen die Erklärung am Wort selbst
  document.body.append(tip);
  let at = null, wait;
  const hide = () => { clearTimeout(wait); tip.hidden = true; at = null; };
  const later = () => { clearTimeout(wait); wait = setTimeout(hide, 200); };
  const show = el => {
    clearTimeout(wait);
    if (at === el) return;
    at = el; tip.textContent = el.dataset.tip; tip.hidden = false; tip.style.left = tip.style.top = "0";
    const r = el.getClientRects()[0], w = tip.offsetWidth, h = tip.offsetHeight, up = r.top - h - 6;
    tip.style.left = `${scrollX + Math.max(8, Math.min(r.left, document.documentElement.clientWidth - w - 8))}px`;
    tip.style.top = `${scrollY + (up > 60 ? up : r.bottom + 6)}px`;
  };
  const word = e => e.target.closest?.(".abbr");
  document.addEventListener("pointerover", e => { if (word(e)) show(word(e)); else if (e.target === tip) clearTimeout(wait); else if (at && at !== document.activeElement) later(); });
  document.addEventListener("focusin", e => { if (word(e)) show(word(e)); else if (at) hide(); });
  document.addEventListener("focusout", e => { if (word(e)) later(); });
  document.addEventListener("click", e => { if (word(e)) show(word(e)); else if (at && e.target !== tip) hide(); });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && at) { hide(); e.stopPropagation(); }
    else if ((e.key === "Enter" || e.key === " ") && word(e)) { e.preventDefault(); show(word(e)); }
  }, true);
  addEventListener("hashchange", hide);
}

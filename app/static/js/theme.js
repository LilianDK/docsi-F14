/* Heller und dunkler Modus, Textbreite, dazu Name oder Logo aus design/marke.js. Ohne eigene Auswahl gilt die Einstellung des Systems. */
{
  const root = document.documentElement, system = matchMedia("(prefers-color-scheme: dark)");
  try { const m = localStorage.getItem("docsi-mode"); if (m === "light" || m === "dark") root.dataset.mode = m; } catch {}
  try { if (localStorage.getItem("docsi-text") === "schmal") root.dataset.text = "schmal"; } catch {}
  const isDark = () => { const m = root.dataset.mode || root.dataset.theme; return m ? m === "dark" : system.matches; };
  const SUN = '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4"/>';
  const MOON = '<path d="M19 14.5A8 8 0 0 1 9.5 5a7.5 7.5 0 1 0 9.5 9.5z"/>';
  addEventListener("DOMContentLoaded", () => {
    const btn = document.getElementById("mode");
    const draw = () => {
      const dark = isDark();
      btn.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${dark ? SUN : MOON}</svg><span>${dark ? T("Hell") : T("Dunkel")}</span>`;
      const logo = dark && MARKE.logoDunkel || MARKE.logo;
      for (const brand of document.querySelectorAll("#brand, .login-name")) {
        brand.textContent = logo ? "" : MARKE.name;
        if (logo) brand.append(Object.assign(new Image(), { src: "design/bilder/" + logo, alt: MARKE.name }));
      }
      btn.setAttribute("aria-label", dark ? T("Hell: hellen Modus einschalten") : T("Dunkel: dunklen Modus einschalten"));
    };
    document.title = MARKE.name;
    btn.addEventListener("click", () => {
      root.dataset.mode = isDark() ? "light" : "dark";
      try { localStorage.setItem("docsi-mode", root.dataset.mode); } catch {}
      draw();
    });
    const width = document.getElementById("text-width"), narrow = () => root.dataset.text === "schmal";
    const drawWidth = () => { width.textContent = narrow() ? T("Text breiter") : T("Text schmaler"); };
    width.addEventListener("click", () => {
      if (narrow()) delete root.dataset.text; else root.dataset.text = "schmal";
      try { localStorage.setItem("docsi-text", narrow() ? "schmal" : "breit"); } catch {}
      drawWidth(); dispatchEvent(new Event("resize"));   // Kommentare neu ausrichten
    });
    drawWidth();
    system.addEventListener("change", draw);
    const themeWatch = new MutationObserver(draw);
    themeWatch.observe(root, { attributes: true, attributeFilter: ["data-theme"] });
    draw();
  });
}

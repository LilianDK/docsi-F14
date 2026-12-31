/* Einstiegsbild. Kommt beim Öffnen ohne Adresse eines Abschnitts, einmal je Browserfenster, und über Name oder Logo oben links.
   Rollen, Wischen, Tippen, Klick oder Taste schiebt es nach oben weg. */
{
  const page = document.getElementById("intro"), name = page.querySelector(".intro-name"), TITLE = MARKE.name, KEY = "docsi-seen";
  const still = matchMedia("(prefers-reduced-motion: reduce)"), rest = () => [...document.body.children].filter(e => e !== page && e.tagName !== "SCRIPT" && !e.matches(".prototype-banner"));
  let open = false, timer, touch = 0, back = null;
  page.querySelector(".intro-sub").textContent = MARKE.untertitel;
  name.setAttribute("aria-label", TITLE);
  const type = n => {
    if (MARKE.logo) { name.innerHTML = ""; name.append(Object.assign(new Image(), { src: "design/bilder/" + MARKE.logo, alt: TITLE })); return; }
    name.textContent = TITLE.slice(0, n); name.classList.toggle("typing", n < TITLE.length);
    if (n < TITLE.length) timer = setTimeout(type, 90, n + 1);
  };
  const show = slide => {
    open = true; back = document.activeElement;
    page.hidden = false;
    document.documentElement.classList.add("entering");
    for (const e of rest()) e.inert = true;
    if (slide) { page.classList.add("away"); page.offsetHeight; }
    page.classList.remove("away");
    clearTimeout(timer); type(still.matches ? TITLE.length : 0);
    page.focus({ preventScroll: true });
  };
  const leave = () => {
    if (!open) return;
    open = false; clearTimeout(timer);
    try { sessionStorage.setItem(KEY, "1"); } catch {}
    page.classList.add("away");
    document.documentElement.classList.remove("entering");
    for (const e of rest()) e.inert = false;
    if (back && back !== document.body) back.focus({ preventScroll: true });
    setTimeout(() => { if (!open) page.hidden = true; }, still.matches ? 0 : 900);
  };
  page.addEventListener("click", leave);
  page.addEventListener("wheel", e => { e.preventDefault(); if (e.deltaY > 0) leave(); }, { passive: false });
  page.addEventListener("touchstart", e => { touch = e.touches[0].clientY; }, { passive: true });
  page.addEventListener("touchmove", e => { e.preventDefault(); if (touch - e.touches[0].clientY > 24) leave(); }, { passive: false });
  addEventListener("keydown", e => { if (open && ["ArrowDown", "PageDown", " ", "Escape", "End", "Enter"].includes(e.key)) { e.preventDefault(); leave(); } });
  document.getElementById("brand").addEventListener("click", () => show(true));
  let seen = false;
  try { seen = !!sessionStorage.getItem(KEY); } catch {}
  if (!location.hash && !seen) show(false);
}

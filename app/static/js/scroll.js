/* Bildlaufleiste wird beim Rollen deutlicher (Klasse rolling, siehe css/books.css) */
{
  const timers = new Map();
  addEventListener("scroll", e => {
    const el = e.target === document ? document.documentElement : e.target;
    el.classList.add("rolling");
    clearTimeout(timers.get(el));
    timers.set(el, setTimeout(() => { el.classList.remove("rolling"); timers.delete(el); }, 900));
  }, { capture: true, passive: true });
}

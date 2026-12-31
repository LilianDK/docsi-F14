/* Hinweis „Prototyp“: Höhe und sichtbarer Teil als --banner-height und --banner, damit Chat und Leiste darunter beginnen (css/app.css) */
{
  const banner = document.querySelector(".prototype-banner"), root = document.documentElement.style;
  const measure = () => {
    root.setProperty("--banner-height", banner.offsetHeight + "px");
    root.setProperty("--banner", Math.max(0, banner.getBoundingClientRect().bottom) + "px");
  };
  addEventListener("scroll", measure, { passive: true });
  new ResizeObserver(measure).observe(banner);
  measure();
}

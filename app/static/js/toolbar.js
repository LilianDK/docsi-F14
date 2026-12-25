/* Kleine Leiste zum Formatieren. Sie erscheint an der Markierung im Text und verschwindet wieder, es gibt keine feste Leiste.
   Mit der Tastatur: Alt+F10 oder „Formatieren“ unter dem Text, dann Pfeiltasten. Escape führt zurück in den Text. */
const Toolbar = {};
{
  const bar = document.getElementById("toolbar"), esc = Links.esc;
  const svg = d => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`;
  const BLOCKS = [["p", "", T("Text")], ["h", "", T("Zwischenüberschrift")], ["ul", "", T("Liste")], ["ol", "", T("Nummerierte Liste")], ...Object.entries(Markdown.TONES).map(([t, name]) => ["note", t, T(name)]), ["code", "", T("Codeblock")]];
  const swatch = (k, id, name) => `<button type="button" class="${k === "c" ? `ink-${id}` : `wash-${id}`}" data-mark="${k}" data-value="${id}" aria-label="${name}" title="${name}">A</button>`;
  bar.innerHTML = [["b", T("Fett (Strg+B)"), `<b>${T("F")}</b>`], ["i", T("Kursiv (Strg+I)"), `<i>${T("K")}</i>`], ["u", T("Unterstrichen (Strg+U)"), "<u>U</u>"], ["s", T("Durchgestrichen"), `<s>${T("D")}</s>`], ["m", T("Code im Satz"), svg("m9 7-5 5 5 5M15 7l5 5-5 5")]]
    .map(([k, name, look]) => `<button type="button" data-mark="${k}" data-value="1" aria-label="${name.replace(/ \(.*/, "")}" title="${name}">${look}</button>`).join("")
    + `<button type="button" data-link aria-label="${T("Verlinken")}" title="${T("Verlinken (Strg+K)")}">${svg("M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1")}</button>
    <button type="button" data-open="tools-color" aria-haspopup="true" aria-expanded="false">${T("Farbe")}</button><button type="button" data-open="tools-block" aria-haspopup="true" aria-expanded="false">${T("Absatz")}</button>
    <button type="button" data-clear aria-label="${T("Formatierung entfernen")}" title="${T("Formatierung entfernen")}">${svg("M6 5h12M12 5l-2 9M5 19h7M15 15l5 5M20 15l-5 5")}</button>
    <div id="tools-color" class="tools-more" hidden><div role="group" aria-label="${T("Textfarbe")}"><span>${T("Text")}</span>${Object.entries(Markdown.INKS).map(x => swatch("c", ...x)).join("")}</div><div role="group" aria-label="${T("Hintergrund")}"><span>${T("Hintergrund")}</span>${Object.entries(Markdown.INKS).map(x => swatch("g", ...x)).join("")}</div></div>
    <div id="tools-block" class="tools-more list" hidden role="group" aria-label="${T("Absatz")}">${BLOCKS.map(([k, t, name]) => `<button type="button" data-block="${k}" data-tone="${t}">${esc(name)}</button>`).join("")}</div>`;
  let area = null, pinned = false, wait, down = false;
  const buttons = () => [...bar.querySelectorAll("button")].filter(b => !b.closest("[hidden]"));
  const more = id => { for (const b of bar.querySelectorAll("[data-open]")) { const on = b.dataset.open === id; b.setAttribute("aria-expanded", on); document.getElementById(b.dataset.open).hidden = !on; } };

  function show() {
    const on = Editor.state(area);
    for (const b of bar.querySelectorAll("[data-mark]")) b.setAttribute("aria-pressed", String(on[b.dataset.mark] || "") === b.dataset.value);
    for (const b of bar.querySelectorAll("[data-block]")) b.setAttribute("aria-pressed", on.kind === b.dataset.block && (on.tone || "") === b.dataset.tone);
    for (const b of bar.querySelectorAll("[data-mark], [data-link], [data-clear], [data-open=tools-color]")) b.disabled = on.kind === "code";
    bar.hidden = false; bar.style.left = "0";   // erst ganz links messen, am Rand würde sie schmaler
    // Über der Markierung, sonst darunter. Am Touchgerät immer darunter, oben steht dort das Menü des Browsers
    const sel = getSelection(), range = sel.rangeCount && area.contains(sel.anchorNode) ? sel.getRangeAt(0) : null, rects = range ? [...range.getClientRects()].filter(r => r.height) : [];
    const box = area.getBoundingClientRect(), first = rects[0] || (range && range.startContainer.nodeType === 1 ? range.startContainer.getBoundingClientRect() : box), last = rects.at(-1) || first;
    const above = first.top - bar.offsetHeight - 8, head = document.getElementById("version").getBoundingClientRect().bottom;
    const under = above < Math.max(head, 0) || matchMedia("(pointer: coarse)").matches;
    bar.style.top = (under ? last.bottom + 8 : above) + scrollY + "px";
    bar.style.left = Math.max(12, Math.min(first.left, innerWidth - bar.offsetWidth - 12)) + "px";
    bar.classList.toggle("under", under);
    const list = buttons(); if (!list.some(b => b.tabIndex === 0 && !b.disabled)) list.forEach((b, i) => { b.tabIndex = i === list.findIndex(x => !x.disabled) ? 0 : -1; });
  }
  function hide() { bar.hidden = true; pinned = false; more(null); for (const b of bar.querySelectorAll("button")) b.tabIndex = -1; }
  function check() {
    const el = document.activeElement, sel = getSelection();
    if (bar.contains(el)) return;
    if (el?.matches?.(".edit") && !down && !el.matches(".composing") && (pinned || (!sel.isCollapsed && el.contains(sel.anchorNode)))) { if (area !== el) more(null); area = el; show(); } else hide();
  }
  Toolbar.open = el => { area = el; pinned = true; Editor.focus(el); show(); (buttons().find(b => !b.disabled)).focus(); };
  Editor.onState = () => { if (!bar.hidden) show(); };

  document.addEventListener("selectionchange", () => { clearTimeout(wait); wait = setTimeout(check, 180); });
  document.addEventListener("pointerdown", e => { down = !!e.target.closest?.(".edit"); if (!bar.contains(e.target) && !e.target.closest?.("[data-do=format]")) hide(); });
  addEventListener("pointerup", () => { down = false; clearTimeout(wait); wait = setTimeout(check, 60); });
  addEventListener("pointercancel", () => { down = false; });
  document.addEventListener("focusout", () => setTimeout(() => { if (!bar.hidden && !bar.contains(document.activeElement) && document.activeElement !== area) hide(); }));
  addEventListener("resize", () => { if (!bar.hidden) check(); });
  document.addEventListener("keydown", e => {
    if (e.altKey && e.key === "F10" && e.target.matches?.(".edit")) { e.preventDefault(); Toolbar.open(e.target); }
    else if (e.key === "Escape" && !bar.hidden) { e.preventDefault(); const back = area; hide(); Editor.focus(back); clearTimeout(wait); }
  });
  bar.addEventListener("mousedown", e => e.preventDefault());   // Markierung behalten
  bar.addEventListener("keydown", e => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key], list = buttons().filter(b => !b.disabled), i = list.indexOf(document.activeElement);
    const to = step ? list.at((i + step) % list.length) : e.key === "Home" ? list[0] : e.key === "End" ? list.at(-1) : null;
    if (!to) return;
    e.preventDefault(); for (const b of bar.querySelectorAll("button")) b.tabIndex = b === to ? 0 : -1; to.focus();
  });
  bar.addEventListener("click", e => {
    const b = e.target.closest("button"), d = b?.dataset;
    if (!b) return;
    if (d.open) { more(b.getAttribute("aria-expanded") === "true" ? null : d.open); show(); if (e.detail === 0) buttons().find(x => x.closest(`#${d.open}`))?.focus(); return; }
    Editor.focus(area);
    if ("link" in d) { const el = area; hide(); return Links.open(el, Docs.book()); }
    if ("clear" in d) Editor.clear(area);
    if (d.mark) Editor.mark(area, d.mark, d.value === "1" ? 1 : d.value);
    if (d.block) Editor.shape(area, d.block, d.tone || undefined);
    if (d.mark && "cg".includes(d.mark) || d.block) more(null);
    if (e.detail === 0) hide(); else show();
  });
  hide();
}

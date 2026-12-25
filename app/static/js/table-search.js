/* Suche über langen Tabellen: Zeilen ohne Treffer verschwinden. Läuft in der App und in der Website aus einem Release. */
const TableSearch = {
  html: name => `<div class="tsearch"><label>${T("In dieser Tabelle suchen")}<input type="search" data-tsearch autocomplete="off" aria-label="${T("Suchen in: {a}", { a: name })}"></label><p role="status"></p></div>`
};
document.addEventListener("input", e => {
  if (!e.target.matches("[data-tsearch]")) return;
  const box = e.target.closest(".tsearch"), rows = [...box.nextElementSibling.querySelectorAll("tbody tr")], words = e.target.value.toLowerCase().split(/\s+/).filter(Boolean);
  let n = 0;
  for (const r of rows) { const low = r.textContent.toLowerCase(), hit = words.every(w => low.includes(w)); r.hidden = !hit; n += hit; }
  box.querySelector("p").textContent = words.length ? T("{a} von {b} Zeilen", { a: n, b: rows.length }) : "";
});

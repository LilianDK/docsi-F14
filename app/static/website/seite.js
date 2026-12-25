/* Was die Seiten der Website können: Hell und Dunkel, Inhalt auf- und zuklappen, Suche. Ohne JavaScript bleiben Text und Inhalt lesbar.
   Danach folgen in derselben Datei die Skripte zum Kopieren von Code und für Abkürzungen. */
{
  const $ = id => document.getElementById(id), root = document.documentElement, esc = s => s.replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);

  const mode = $("mode"), system = matchMedia("(prefers-color-scheme: dark)"), dark = () => root.dataset.mode ? root.dataset.mode === "dark" : system.matches;
  const draw = () => { mode.textContent = dark() ? T("Hell") : T("Dunkel"); };
  mode.addEventListener("click", () => { root.dataset.mode = dark() ? "light" : "dark"; try { localStorage.setItem("docsi-website-mode", root.dataset.mode); } catch {} draw(); });
  system.addEventListener("change", draw); mode.hidden = false; draw();

  // Auf schmalen Fenstern ist der Inhalt eingeklappt (design/stil.css)
  const menu = $("menu"), nav = $("nav");
  const open = on => { menu.setAttribute("aria-expanded", on); root.classList.toggle("nav-open", on); };
  menu.hidden = false; root.classList.add("js");
  menu.addEventListener("click", () => open(menu.getAttribute("aria-expanded") !== "true"));
  nav.addEventListener("click", e => { if (e.target.closest("a")) open(false); });

  // Der Text für die Suche liegt in einer eigenen Datei und wird erst geladen, wenn jemand sucht
  const input = $("q"), hits = $("hits"), found = $("found"), MOST = 30;
  let ready;
  const load = () => ready ||= new Promise((ok, no) => { const s = document.createElement("script"); s.src = "design/suche.js"; s.onload = () => ok(SUCHE.map(([url, title, text]) => ({ url, title, text, low: text.toLowerCase(), head: title.toLowerCase() }))); s.onerror = no; document.head.append(s); });
  const mark = (text, words) => esc(text).replace(new RegExp(`(${words.map(w => esc(w).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi"), "<mark>$1</mark>");
  const around = (t, words) => { const at = Math.max(0, Math.min(...words.map(w => t.low.indexOf(w)).filter(i => i >= 0), t.text.length) - 40), from = at && t.text.indexOf(" ", at) + 1; return `${from ? "… " : ""}${mark(t.text.slice(from, from + 150), words)}${t.text.length > from + 150 ? " …" : ""}`; };
  async function search() {
    const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
    root.classList.toggle("finding", !!words.length); hits.hidden = !words.length;
    if (!words.length) { found.textContent = ""; return; }
    let all; try { all = await load(); } catch { found.textContent = T("Die Suche lässt sich nicht laden."); return; }
    if (input.value.toLowerCase().split(/\s+/).filter(Boolean).join() !== words.join()) return;
    const score = t => words.filter(w => t.head.includes(w)).length * 10 + words.reduce((n, w) => n + Math.min(5, t.low.split(w).length - 1), 0);
    const list = all.filter(t => words.every(w => t.low.includes(w) || t.head.includes(w))).sort((a, b) => score(b) - score(a));
    found.textContent = list.length === 1 ? T("1 Treffer") : list.length > MOST ? T("{a} Treffer, die besten {b}", { a: list.length, b: MOST }) : list.length ? T("{a} Treffer", { a: list.length }) : T("Nichts gefunden");
    hits.innerHTML = list.slice(0, MOST).map(t => `<li><a href="${esc(t.url)}"><b>${mark(t.title, words)}</b><span>${around(t, words)}</span></a></li>`).join("");
  }
  $("find").hidden = false;
  input.addEventListener("input", search);
  $("find").addEventListener("submit", e => { e.preventDefault(); hits.querySelector("a")?.focus(); });
  $("find").addEventListener("keydown", e => { if (e.key === "Escape") { input.value = ""; search(); } });
  // Ein Treffer auf derselben Seite lädt sie nicht neu
  hits.addEventListener("click", e => { if (e.target.closest("a")) { input.value = ""; search(); } });
}

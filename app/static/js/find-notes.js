/* Suche über die Kommentare des offenen Buchs. Der Browser kennt nur Kommentare aus Büchern, die das Konto lesen darf. */
{
  const $ = id => document.getElementById(id), { esc, when } = Docs;
  const box = $("find-notes"), input = $("note-q"), panel = $("note-hits"), toggle = $("find-open");
  const STATES = { all: [T("Alle"), () => true], open: [T("Offen"), h => !h.root.done], done: [T("Erledigt"), h => h.root.done] };
  let state = "all", bookId = null;

  // Ein Treffer je Faden. Alle Suchwörter müssen im Faden vorkommen: Text, Stelle, Person oder Abschnitt
  const hits = words => Docs.topics().flatMap(t => Book.threads(t.id).flatMap(root => {
    const all = [root, ...root.replies], low = k => `${k.text} ${Notes.text(k)} ${k.quote || ""} ${Team.name(k.who)}`.toLowerCase();
    const whole = [t.nr, t.title, ...all.map(low)].join(" ").toLowerCase();
    if (!words.every(w => whole.includes(w))) return [];
    return [{ t, root, k: all.find(k => words.some(w => low(k).includes(w))) || root }];
  })).sort((a, b) => a.k.at < b.k.at ? 1 : -1);
  // Fundstellen hervorheben, lange Texte rund um die erste kürzen
  const show = (text, words) => {
    const low = text.toLowerCase(), first = Math.min(...words.map(w => low.indexOf(w)).filter(i => i >= 0), text.length);
    const from = first < text.length && first > 80 ? first - 40 : 0, part = text.slice(from, from + 160);
    const re = words.length && new RegExp(`(${words.map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
    return (from ? "… " : "") + (re ? part.split(re).map((s, i) => i % 2 ? `<b>${esc(s)}</b>` : esc(s)).join("") : esc(part)) + (from + 160 < text.length ? " …" : "");
  };

  function draw() {
    if (panel.hidden) return;
    const words = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean), all = hits(words), list = all.filter(STATES[state][1]);
    const html = `<div class="kinds2" role="group" aria-label="${T("Welche Kommentare")}">${Object.entries(STATES).map(([id, [name, is]]) => `<button type="button" id="note-${id}" data-state="${id}" aria-pressed="${id === state}">${name} ${all.filter(is).length}</button>`).join("")}</div>
      ${list.length ? `<ul>${list.map(({ t, root, k }) => `<li><button type="button" id="hit-${esc(k.id)}" data-topic="${t.id}" data-id="${esc(root.id)}">
        <small>${esc(t.nr)} ${esc(t.title)}${root.done ? `, ${T("erledigt")}` : ""}</small>${root.quote ? `<i>${show(root.quote, words)}</i>` : ""}<span>${show(Notes.text(k), words)}</span><small>${show(Team.name(k.who), words)}, ${esc(when(k.at))}</small></button></li>`).join("")}</ul>` : `<p>${words.length ? T("Kein Kommentar gefunden.") : T("Hier gibt es noch keine Kommentare.")}</p>`}`;
    if (panel.dataset.html === html) return;
    const focus = panel.contains(document.activeElement) && document.activeElement.id;
    panel.innerHTML = panel.dataset.html = html;
    if (focus) ($(focus) || input).focus({ preventScroll: true });
  }
  const open = on => { panel.hidden = !on; draw(); };
  // Das Suchfeld steht erst da, wenn man es über die Lupe holt
  const search = on => {
    if (box.hidden !== on) return;
    box.hidden = !on; toggle.setAttribute("aria-expanded", on); Notes.align();
    if (on) input.focus(); else open(false);
  };
  toggle.addEventListener("click", () => search(box.hidden));

  input.addEventListener("focus", () => open(true));
  input.addEventListener("click", () => open(true));
  input.addEventListener("input", () => open(true));
  box.addEventListener("keydown", e => {
    if (e.key === "Escape") { e.preventDefault(); search(false); toggle.focus(); return; }
    const rows = [...panel.querySelectorAll("li button")], i = rows.indexOf(document.activeElement);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); (rows[i + (e.key === "ArrowDown" ? 1 : -1)] || (i < 0 ? null : e.key === "ArrowUp" ? input : rows[i]))?.focus(); }
    if (e.key === "Enter" && e.target === input) rows[0]?.click();
  });
  document.addEventListener("pointerdown", e => { if (!box.contains(e.target) && !toggle.contains(e.target)) input.value ? open(false) : search(false); });
  box.addEventListener("focusout", e => { if (e.relatedTarget && !box.contains(e.relatedTarget)) open(false); });
  panel.addEventListener("click", e => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.state) { state = b.dataset.state; return draw(); }
    search(false); Notes.go(b.dataset.topic, b.dataset.id);
  });
  // Anderes Buch, andere Kommentare: Suche leeren
  Docs.onChapter = id => { if (id !== bookId) { bookId = id; input.value = ""; search(false); } draw(); };
  Store.listeners.push(draw);
}

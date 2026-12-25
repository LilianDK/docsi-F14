/* Seite „Wortliste“: welches Wort in diesem Projekt gilt und welche dafür nicht. Die Schreibhilfe weist darauf hin, die KI hält sich daran.
   Mit Abkürzung steht das Wort auch im Abkürzungsverzeichnis, siehe abbreviations.js */
const Terms = {};
{
  const $ = id => document.getElementById(id), split = s => s.split(/[,;\n]/).map(x => x.trim()).filter(Boolean);
  let order = [], removed = null;

  // Zeilen bleiben stehen, damit beim Tippen nichts verloren geht, wenn andere etwas ändern. Neue stehen unten, bis die Seite neu geöffnet wird
  function draw() {
    const all = Store.data.terms, box = $("term-list");
    order = [...order.filter(id => all[id]), ...Object.keys(all).filter(id => !order.includes(id)).sort((a, b) => all[a].word.localeCompare(all[b].word, "de"))];
    const rows = order.map(id => {
      let el = [...box.children].find(e => e.dataset.id === id);
      if (!el) {
        el = document.createElement("div"); el.className = "term"; el.dataset.id = id;
        el.innerHTML = `<label>${T("Abkürzung")}<input maxlength="20" autocomplete="off" data-k="short" id="short-${id}"></label><label>${T("Dieses Wort gilt")}<input maxlength="80" autocomplete="off" data-k="word" id="word-${id}"></label>
          <label>${T("Dafür nicht, mit Komma getrennt")}<input maxlength="800" autocomplete="off" data-k="avoid" id="avoid-${id}"></label><button type="button" class="link">${T("Entfernen")}</button>
          <label class="term-note">${T("Erklärung (optional)")}<input maxlength="300" autocomplete="off" data-k="note" id="note-${id}"></label>`;
      }
      const now = { ...all[id], avoid: all[id].avoid.join(", ") };
      for (const f of el.querySelectorAll("input")) { if (f !== document.activeElement && f.value !== now[f.dataset.k]) f.value = now[f.dataset.k]; f.readOnly = !Store.canWrite(); }
      el.querySelector(".term-note").hidden = !all[id].short;   // erklärt wird nur, was im Verzeichnis steht
      return el;
    });
    if (rows.length !== box.children.length || rows.some((r, i) => r !== box.children[i])) {
      const focus = document.activeElement?.id;
      box.replaceChildren(...rows);
      if (focus && document.activeElement?.id !== focus) $(focus)?.focus();
    }
    $("term-none").hidden = !!rows.length;
    $("term-add").disabled = !Store.canWrite();
    $("term-undo").hidden = !removed;
    if (removed) $("term-undo").firstChild.textContent = T("„{a}“ entfernt.", { a: removed.word || removed.short || T("Ohne Wort") })+" ";
    $("term-state").textContent = Store.status();
    found(Object.values(all));
  }
  // Abkürzungen aus Büchern, die man bearbeiten darf. Nur suchen, wenn die Seite offen ist
  function found(terms) {
    if ($("terms").hidden) return;
    const list = Abbr.suggest(Docs.books().filter(b => b.level > 2), terms), box = $("term-found");
    const html = list.map(a => `<li><b>${Links.esc(a.short)}</b><span>${a.long ? Links.esc(a.long) : T("{a} Mal im Text", { a: a.count })}</span><button type="button" class="link" data-short="${Links.esc(a.short)}" data-long="${Links.esc(a.long)}" aria-label="${T("{a} aufnehmen", { a: Links.esc(a.short) })}">${T("Aufnehmen")}</button></li>`).join("");
    box.hidden = !list.length;
    if (box.dataset.html !== html) box.querySelector("ul").innerHTML = box.dataset.html = html;
  }
  $("term-found").addEventListener("click", e => {
    const { short, long } = e.target.dataset;
    if (!short || !Store.canWrite()) return;
    const id = Store.newId(); removed = null;
    Store.put("terms", id, { short, word: long, note: "", avoid: [] });
    draw(); $("word-" + id).focus();
  });
  $("term-list").addEventListener("input", e => {
    const row = e.target.closest(".term"), { short, word, avoid, note } = Object.fromEntries([...row.querySelectorAll("input")].map(f => [f.dataset.k, f.value]));
    Store.put("terms", row.dataset.id, { short: short.trim(), word: word.trim(), note: note.trim(), avoid: split(avoid).slice(0, 20).map(a => a.slice(0, 80)) }, 600);
    draw();
  });
  $("term-list").addEventListener("click", e => {
    if (!e.target.closest("button")) return;
    const { id } = e.target.closest(".term").dataset;
    removed = { id, ...Store.data.terms[id] };
    Store.put("terms", id, null);
    draw(); $("term-undo-btn").focus();
  });
  $("term-undo-btn").addEventListener("click", () => {
    const { id, ...entry } = removed; removed = null;
    Store.put("terms", id, entry);
    draw(); $("word-" + id).focus();
  });
  $("term-add").addEventListener("click", () => {
    const id = Store.newId(); removed = null;
    Store.put("terms", id, { short: "", word: "", note: "", avoid: [] });
    draw(); $("word-" + id).focus();
  });
  Terms.show = draw;
  Store.listeners.push(draw);
  draw();
}

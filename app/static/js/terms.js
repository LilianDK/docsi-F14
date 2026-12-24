/* Seite „Wortliste“: welches Wort in diesem Projekt gilt und welche dafür nicht. Die Schreibhilfe weist darauf hin, die KI hält sich daran. */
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
        el.innerHTML = `<label>Dieses Wort gilt<input maxlength="80" autocomplete="off" data-k="word" id="word-${id}"></label>
          <label>Dafür nicht, mit Komma getrennt<input maxlength="800" autocomplete="off" data-k="avoid" id="avoid-${id}"></label><button type="button" class="link">Entfernen</button>`;
      }
      const now = { word: all[id].word, avoid: all[id].avoid.join(", ") };
      for (const f of el.querySelectorAll("input")) { if (f !== document.activeElement && f.value !== now[f.dataset.k]) f.value = now[f.dataset.k]; f.readOnly = !Store.canWrite(); }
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
    if (removed) $("term-undo").firstChild.textContent = `„${removed.word || "Ohne Wort"}“ entfernt.`;
    $("term-state").textContent = Store.status();
  }
  $("term-list").addEventListener("input", e => {
    const row = e.target.closest(".term"), [word, avoid] = [...row.querySelectorAll("input")].map(f => f.value);
    Store.put("terms", row.dataset.id, { word: word.trim(), avoid: split(avoid).slice(0, 20).map(a => a.slice(0, 80)) }, 600);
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
    const { id, word, avoid } = removed; removed = null;
    Store.put("terms", id, { word, avoid });
    draw(); $("word-" + id).focus();
  });
  $("term-add").addEventListener("click", () => {
    const id = Store.newId(); removed = null;
    Store.put("terms", id, { word: "", avoid: [] });
    draw(); $("word-" + id).focus();
  });
  Store.listeners.push(draw);
  draw();
}

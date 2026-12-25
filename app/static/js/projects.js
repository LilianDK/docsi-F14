/* Seite „Projekte“: wechseln, anlegen, Code einlesen, Vollständigkeit, Export mit Referenz, löschen. Ändern dürfen nur Administratoren. */
const Projects = { list: [] };
{
  const $ = id => document.getElementById(id), esc = Links.esc, say = (s, bad) => { $("project-state").textContent = s; $("project-state").classList.toggle("bad", !!bad); };
  const day = at => new Date(at).toLocaleDateString("de-DE", { dateStyle: "medium" });
  let sure = false, llm = "", shown = "";

  const coverage = c => {
    if (!c.total) return "";
    const p = Math.floor(c.documented / c.total * 100);
    return `<p><b>${p} %</b> der Module, Klassen und Funktionen haben eine Beschreibung im Code (${c.documented} von ${c.total}).</p><meter min="0" max="100" value="${p}">${p} %</meter>
      ${c.missing.length ? `<details><summary>Hier fehlt sie noch: ${c.missing.length}</summary><ul>${c.missing.map(m => `<li><code>${esc(m.name)}</code> <span class="meta">${esc(m.path)}, Zeile ${m.line}</span></li>`).join("")}</ul></details>` : ""}`;
  };
  Projects.draw = () => {
    const now = Store.project, src = now?.source, admin = Store.me.admin;
    const html = `<h1>Projekte</h1>
      <p class="intro">${Projects.list.length ? "Jedes Projekt hat seine eigenen Bücher." : admin ? "Noch kein Projekt. Legen Sie unten das erste an." : "Für Ihr Konto ist noch kein Projekt freigegeben. Bitte wenden Sie sich an die Verwaltung."}</p>
      <ul class="plist">${Projects.list.map(p => `<li${p.id === now?.id ? ' aria-current="true"' : ""}><button type="button" data-open="${p.id}">${esc(p.name)}</button><span class="meta">${p.id === now?.id ? "Geöffnet, a" : "A"}ngelegt am ${esc(day(p.created))}</span></li>`).join("")}</ul>
      ${admin ? `<form id="project-new" class="user" autocomplete="off"><h2>Neues Projekt</h2>
        <label>Name<input id="project-name" maxlength="60" required></label>
        <label>Code, als ZIP oder einzelne Python-Dateien. Geht auch später<input id="project-files" type="file" multiple accept=".zip,.py,.pyi,.md,.txt,.rst"></label>
        <p class="edited">Der Code wird nur gelesen, nie ausgeführt.</p><button class="add" type="submit">Projekt anlegen</button></form>` : ""}
      ${now && (src || admin) ? `<section><h2>Code von ${esc(now.name)}</h2>
        ${src?.modules ? `<p>${src.modules} ${src.modules === 1 ? "Modul" : "Module"} eingelesen.</p>${coverage(src.coverage)}${src.notes.length ? `<details><summary>Hinweise beim Einlesen: ${src.notes.length}</summary><ul>${src.notes.map(n => `<li>${esc(n)}</li>`).join("")}</ul></details>` : ""}` : "<p>Noch kein Code eingelesen.</p>"}
        <p class="acts">${admin ? `<label class="link">${src?.modules ? "Neuen Stand einlesen" : "Code einlesen"}<input id="project-source" type="file" multiple accept=".zip,.py,.pyi,.md,.txt,.rst"></label>` : ""}
        ${src?.modules ? '<button type="button" class="link" data-export>Vollständige Dokumentation mit Code-Referenz als Sphinx-Projekt</button>' : ""}
        ${admin ? `<a class="link" href="#zugriff">Zugriff verwalten</a><button type="button" class="link" data-drop>${sure ? "Wirklich alles löschen? Texte und Releases sind dann weg" : "Projekt löschen"}</button>` : ""}</p></section>` : ""}
      ${now && Store.books.some(b => b.level > 2) ? `<section><h2>Wortliste</h2><p>Welche Wörter in ${esc(now.name)} gelten. Die Schreibhilfe und die KI richten sich danach.</p><p class="acts"><a class="link" href="#woerter">Wortliste öffnen</a></p></section>` : ""}
      ${now && Store.level("kern") > 2 ? `<section><h2>Eingang</h2><p>Ergebnisse aus Besprechungen, die bloodhound schickt, und welche Stellen der Dokumentation sie betreffen.</p><p class="acts"><a class="link" href="#eingang">Eingang öffnen</a></p></section>` : ""}
      <section><h2>KI</h2><p id="llm-state">${esc(llm || "Wird geprüft …")}</p></section>`;
    // Eingaben im Formular bleiben stehen, solange sich nichts geändert hat
    if (html !== shown) { const name = $("project-name")?.value; $("projects-body").innerHTML = shown = html; if (name) $("project-name").value = name; }
  };
  Projects.show = async () => {
    sure = false; say(""); Projects.draw();
    try {
      const h = await Api.json("GET", "health");
      llm = h.llm === "ok" ? `Bereit. Modell ${h.llm_model}.` : h.llm === "model_missing" ? `Das Modell ${h.llm_model} fehlt auf dem KI-Server. Vorhanden: ${(h.llm_models || []).join(", ") || "keins"}.` : `Das Modell ${h.llm_model} ist ${h.llm}. Schreiben, Releases und Export gehen trotzdem.`;
      llm += " Schreibhilfe: " + ({ ok: `findet Doppeltes auch in anderen Worten, mit ${h.embed_model}.`, off: "vergleicht nur Wörter, ein Embedding-Modell ist nicht eingestellt.",
        missing: `vergleicht nur Wörter, das Modell ${h.embed_model} fehlt auf dem KI-Server.`,
        weak: `vergleicht nur Wörter, das Modell ${h.embed_model} unterscheidet Doppeltes nicht gut genug.` }[h.embed] || `vergleicht nur Wörter, das Modell ${h.embed_model} antwortet nicht.`);
    } catch (e) { llm = e.text; }
    Projects.draw();
  };
  const files = input => [...input.files].map(f => ["files", f]);
  $("projects").addEventListener("submit", async e => {
    e.preventDefault();
    const btn = e.target.querySelector("[type=submit]");
    btn.disabled = true; say("Projekt wird angelegt …");
    try { Session.open((await Api.json("POST", "projects", Api.form([["name", $("project-name").value], ...files($("project-files"))]))).id); } catch (e) { say(e.text, true); btn.disabled = false; }
  });
  $("projects").addEventListener("change", async e => {
    if (e.target.id !== "project-source" || !e.target.files.length) return;
    say("Code wird eingelesen …");
    try { await Api.send("PUT", Store.url("/source"), Api.form(files(e.target))); await Store.poll(); say("Code eingelesen. Texte und Releases sind unverändert."); } catch (e) { say(e.text, true); }
    shown = ""; Projects.draw();
  });
  $("projects").addEventListener("click", async e => {
    const b = e.target.closest("button");
    if (!b) return;
    try {
      if (b.dataset.open && b.dataset.open !== Store.project?.id) { await Store.flush(); return Session.open(b.dataset.open); }
      if (b.dataset.open) location.hash = "";
      if ("export" in b.dataset) { say("Wird erstellt …"); await Api.save(Store.url("/books/kern/export?reference=true")); say("Gespeichert."); }
      if ("drop" in b.dataset) {
        if (!sure) { sure = true; Projects.draw(); document.querySelector("[data-drop]").focus(); return; }
        await Api.send("DELETE", Store.url("")); Session.gone();
      }
    } catch (e) { say(e.text, true); }
  });
}

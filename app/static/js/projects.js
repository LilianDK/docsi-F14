/* Seite „Projekte“: wechseln, anlegen, Code einlesen, Vollständigkeit, Export mit Referenz, Papierkorb. Ändern dürfen nur Administratoren. */
const Projects = { list: [] };
{
  const $ = id => document.getElementById(id), esc = Links.esc, say = (s, bad) => { $("project-state").textContent = s; $("project-state").classList.toggle("bad", !!bad); };
  const day = at => new Date(at).toLocaleDateString(T.locale, { dateStyle: "medium" });
  let asked = "", trash = [], llm = "", shown = "";   // asked: Projekt, dessen Name zum Löschen eingetippt werden soll

  const coverage = c => {
    if (!c.total) return "";
    const p = Math.floor(c.documented / c.total * 100);
    return `<p><b>${p} %</b> ${T("der Module, Klassen und Funktionen haben eine Beschreibung im Code ({a} von {b}).", { a: c.documented, b: c.total })}</p><meter min="0" max="100" value="${p}">${p} %</meter>
      ${c.missing.length ? `<details><summary>${T("Hier fehlt sie noch: {a}", { a: c.missing.length })}</summary><ul>${c.missing.map(m => `<li><code>${esc(m.name)}</code> <span class="meta">${T("{a}, Zeile {b}", { a: esc(m.path), b: m.line })}</span></li>`).join("")}</ul></details>` : ""}`;
  };
  // Löschen braucht den eingetippten Namen, damit niemand das falsche Projekt trifft
  const confirm = (p, forever) => `<form class="user confirm" data-confirm="${p.id}" autocomplete="off"><h3>${T(forever ? "„{a}“ endgültig löschen" : "„{a}“ löschen", { a: esc(p.name) })}</h3>
    <p>${forever ? T("Alle Texte, Kommentare, Bilder und Releases gehen verloren. Das lässt sich nicht rückgängig machen.") : T("Das Projekt kommt mit allen Texten, Kommentaren und Releases für 30 Tage in den Papierkorb. So lange lässt es sich zurückholen.")}</p>
    <label>${T("Zur Bestätigung den Projektnamen eintippen")}<input id="project-confirm" maxlength="200" required></label>
    <p class="acts"><button class="add" type="submit">${forever ? T("Endgültig löschen") : T("In den Papierkorb")}</button><button type="button" data-cancel>${T("Abbrechen")}</button></p></form>`;
  Projects.draw = () => {
    const now = Store.project, src = now?.source, admin = Store.me.admin;
    const html = `<h1>${T("Projekte")}</h1>
      <p class="intro">${Projects.list.length ? T("Jedes Projekt hat seine eigenen Bücher.") : admin ? T("Noch kein Projekt. Legen Sie unten das erste an.") : T("Für Ihr Konto ist noch kein Projekt freigegeben. Bitte wenden Sie sich an die Verwaltung.")}</p>
      <ul class="plist">${Projects.list.map(p => `<li${p.id === now?.id ? ' aria-current="true"' : ""}><button type="button" data-open="${p.id}">${esc(p.name)}</button><span class="meta">${T(p.id === now?.id ? "Geöffnet, angelegt am {a}" : "Angelegt am {a}", { a: esc(day(p.created)) })}</span></li>`).join("")}</ul>
      ${admin ? `<form id="project-new" class="user" autocomplete="off"><h2>${T("Neues Projekt")}</h2>
        <label>${T("Name")}<input id="project-name" maxlength="60" required></label>
        <label>${T("Code, als ZIP oder einzelne Python-Dateien. Geht auch später")}<input id="project-files" type="file" multiple accept=".zip,.py,.pyi"></label>
        <p class="edited">${T("Der Code wird nur gelesen, nie ausgeführt.")}</p><button class="add" type="submit">${T("Projekt anlegen")}</button></form><p class="acts"><label class="link">${T("Projekt aus einer Datei von docsi einlesen")}<input id="project-package" type="file" accept=".zip"></label></p>` : ""}
      ${now && (src || admin) ? `<section><h2>${T("Code von {a}", { a: esc(now.name) })}</h2>
        ${src?.modules ? `<p>${src.modules} ${src.modules === 1 ? T("Modul") : T("Module")} ${T("eingelesen.")}</p>${coverage(src.coverage)}${src.notes.length ? `<details><summary>${T("Hinweise beim Einlesen: {a}", { a: src.notes.length })}</summary><ul>${src.notes.map(n => `<li>${esc(T.said(n))}</li>`).join("")}</ul></details>` : ""}` : `<p>${T("Noch kein Code eingelesen.")}</p>`}
        <p class="acts">${admin ? `<label class="link">${src?.modules ? T("Neuen Stand einlesen") : T("Code einlesen")}<input id="project-source" type="file" multiple accept=".zip,.py,.pyi"></label>` : ""}
        ${Store.level("kern") > 2 ? `<a class="link" href="#abgleich">${T("Abgleich mit Code und Dokumenten")}</a>` : ""}
        ${src?.modules ? `<button type="button" class="link" data-export>${T("Vollständige Dokumentation mit Code-Referenz als Sphinx-Projekt")}</button>` : ""}
        ${admin ? `<button type="button" class="link" data-package>${T("Projekt als Datei sichern")}</button><a class="link" href="#zugriff">${T("Zugriff verwalten")}</a><button type="button" class="link" data-ask="${now.id}">${T("Projekt löschen")}</button>` : ""}</p>${asked === now.id ? confirm(now) : ""}</section>` : ""}
      ${now && Store.books.some(b => b.level > 2) ? `<section><h2>${T("Wortliste")}</h2><p>${T("Welche Wörter in {a} gelten. Die Schreibhilfe und die KI richten sich danach.", { a: esc(now.name) })}</p><p class="acts"><a class="link" href="#woerter">${T("Wortliste öffnen")}</a></p></section>` : ""}
      ${now && Store.level("kern") > 2 ? `<section><h2>${T("Eingang")}</h2><p>${T("Neue Begriffe aus der Dokumentation und Ergebnisse aus Besprechungen, die bloodhound schickt.")}</p><p class="acts"><a class="link" href="#eingang">${T("Eingang öffnen")}</a></p></section>` : ""}
      ${admin && trash.length ? `<section><h2>${T("Papierkorb")}</h2><ul class="plist trash">${trash.map(p => `<li><span><b>${esc(p.name)}</b> <span class="meta">${T("Gelöscht am {a}", { a: esc(day(p.removed)) })}${p.who ? ` ${T("von {a}", { a: esc(p.who) })}` : ""}${T(", bleibt bis {a}", { a: esc(day(p.until)) })}</span></span>
        <span class="acts"><button type="button" class="link" data-restore="${p.id}" aria-label="${T("{a} wiederherstellen", { a: esc(p.name) })}">${T("Wiederherstellen")}</button><button type="button" class="link" data-ask="${p.id}" aria-label="${T("{a} endgültig löschen", { a: esc(p.name) })}">${T("Endgültig löschen")}</button></span>${asked === p.id ? confirm(p, true) : ""}</li>`).join("")}</ul></section>` : ""}
      <section><h2>${T("KI")}</h2><p id="llm-state">${esc(llm || T("Wird geprüft …"))}</p>${admin ? `<p class="acts"><a class="link" href="#suche">${T("KI und Suche einstellen")}</a></p>` : ""}</section>`;
    // Eingaben im Formular bleiben stehen, solange sich nichts geändert hat
    if (html !== shown) { const kept = ["project-name", "project-confirm"].map(id => [id, $(id)?.value]); $("projects-body").innerHTML = shown = html; for (const [id, v] of kept) if (v && $(id)) $(id).value = v; }
  };
  Projects.show = async () => {
    asked = ""; say(""); Projects.draw();
    if (Store.me.admin) try { trash = await Api.json("GET", "trash"); Projects.draw(); } catch (e) { say(e.text, true); }
    try {
      const h = await Api.json("GET", "health");
      llm = h.llm === "ok" ? T("Bereit. Modell {a}.", { a: h.llm_model }) : h.llm === "model_missing" ? `${T("Das Modell {a} fehlt auf dem KI-Server. Vorhanden:", { a: h.llm_model })} ${(h.llm_models || []).join(", ") || T("keins")}.` : T("Das Modell {a} ist {b}. Schreiben, Releases und Export gehen trotzdem.", { a: h.llm_model, b: T.said(h.llm) });
      llm += " " + T("Schreibhilfe:") + " " + ({ ok: T("findet Doppeltes auch in anderen Worten, mit {a}.", { a: h.embed_model }), off: T("vergleicht nur Wörter, ein Embedding-Modell ist nicht eingestellt."),
        missing: T("vergleicht nur Wörter, das Modell {a} fehlt auf dem KI-Server.", { a: h.embed_model }),
        weak: T("vergleicht nur Wörter, das Modell {a} unterscheidet Doppeltes nicht gut genug.", { a: h.embed_model }) }[h.embed] || T("vergleicht nur Wörter, das Modell {a} antwortet nicht.", { a: h.embed_model }));
    } catch (e) { llm = e.text; }
    Projects.draw();
  };
  const files = input => [...input.files].map(f => ["files", f]);
  $("projects").addEventListener("submit", async e => {
    e.preventDefault();
    const btn = e.target.querySelector("[type=submit]"), id = e.target.dataset.confirm;
    if (id) {
      const forever = trash.some(p => p.id === id), body = { name: $("project-confirm").value };
      btn.disabled = true;
      try {
        await Api.send("POST", forever ? `trash/${id}/erase` : Store.url("/remove"), body);
        if (!forever) return Session.gone();
        await Projects.show(); say(T("Endgültig gelöscht."));
      } catch (e) { say(e.text, true); btn.disabled = false; $("project-confirm")?.focus(); }
      return;
    }
    btn.disabled = true; say(T("Projekt wird angelegt …"));
    try { Session.open((await Api.json("POST", "projects", Api.form([["name", $("project-name").value], ...files($("project-files"))]))).id); } catch (e) { say(e.text, true); btn.disabled = false; }
  });
  $("projects").addEventListener("change", async e => {
    if (e.target.id === "project-package" && e.target.files.length) {
      say(T("Projekt wird eingelesen …"));
      try { const { id } = await Api.json("POST", "packages", Api.form([["file", e.target.files[0]]])); await Store.flush(); return Session.open(id); } catch (x) { say(x.text, true); shown = ""; return Projects.draw(); }
    }
    if (e.target.id !== "project-source" || !e.target.files.length) return;
    say(T("Code wird eingelesen …"));
    try { const { sheet } = await Api.json("PUT", Store.url("/source"), Api.form(files(e.target))); await Store.poll(); if (sheet) return void (location.hash = `abgleich-${sheet.id}`); say(T("Code eingelesen. Texte und Releases sind unverändert.")); } catch (e) { say(e.text, true); }
    shown = ""; Projects.draw();
  });
  $("projects").addEventListener("click", async e => {
    const b = e.target.closest("button");
    if (!b) return;
    try {
      if (b.dataset.open && b.dataset.open !== Store.project?.id) { await Store.flush(); return Session.open(b.dataset.open); }
      if (b.dataset.open) location.hash = "";
      if ("export" in b.dataset) { say(T("Wird erstellt …")); await Api.save(Store.url("/books/kern/export?reference=true")); say(T("Gespeichert.")); }
      if ("package" in b.dataset) { say(T("Wird erstellt …")); await Store.flush(); await Api.save(Store.url("/package")); say(T("Gespeichert. Enthalten sind Texte, Tabellen, Bilder, Deckblätter und die Wortliste, keine Kommentare, Releases oder Konten.")); }
      if (b.dataset.ask) { $("project-confirm") && ($("project-confirm").value = ""); asked = b.dataset.ask; say(""); Projects.draw(); $("project-confirm").focus(); }
      if ("cancel" in b.dataset) { const id = asked; asked = ""; say(""); Projects.draw(); document.querySelector(`[data-ask="${id}"]`).focus(); }
      if (b.dataset.restore) { await Api.send("POST", `trash/${b.dataset.restore}/restore`); await Store.flush(); Session.open(b.dataset.restore); }
    } catch (e) { say(e.text, true); }
  });
}

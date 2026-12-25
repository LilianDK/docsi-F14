/* Softwarebestandteile (SBOM): Im Kapitel <Buch>-sbom steht am Ende die Tabelle aus der hochgeladenen Datei. Der Server liest sie (app/sbom.py).
   b.sbom ist { id, name, … } und fehlt, solange es keine Datei gibt. Die Tabelle wird je Stand einmal geholt, denn sie kann Tausende Zeilen haben. */
const Sbom = {
  is: (t, b) => t.id === `${b.id}-sbom`,
  loaded: new Map(),   // id des Stands -> Tabelle, null solange sie unterwegs ist
  table(b) {
    if (!b.sbom || b.release) return null;
    const { id } = b.sbom;
    if (!this.loaded.has(id)) {
      this.loaded.set(id, null);
      Api.json("GET", Store.url(`/books/${b.id}/sbom/${id}`)).then(t => { this.loaded.set(id, Tables.norm(t)); Store.emit(); }, () => setTimeout(() => this.loaded.delete(id), 10000));
    }
    return this.loaded.get(id);
  },
  link: b => `<a href="api/${Store.url(`/books/${b.id}/sbom/${b.sbom.id}/file`)}" download>${Links.esc(T("Datei herunterladen: {a}", { a: b.sbom.name }))}</a>`,
  // Unter der Tabelle beim Lesen. In der Website gibt es keinen Server, dort steht nur die Tabelle
  source: (t, b) => Sbom.is(t, b) && b.sbom && !b.site ? `<p class="parts-file">${Sbom.link(b)}</p>` : "",
  // Beim Bearbeiten
  editor(t, b) {
    if (!this.is(t, b)) return "";
    const { esc } = Links, s = b.sbom, can = Store.level("kern") > 2;
    return `<div class="parts-file"><p>${s ? `${T("{a} Bestandteile, eingelesen am {b} von {c}.", { a: s.count, b: esc(Docs.when(s.at)), c: esc(Team.name(s.who)) })} ${this.link(b)}` : T("Noch keine Datei. Möglich sind CycloneDX und SPDX als JSON, als Ersatz auch Lock-Dateien wie package-lock.json oder uv.lock.")}</p>
      ${can ? `<p><button type="button" class="link" data-sbom>${s ? T("Neue Datei einlesen") : T("Datei einlesen")}</button> <span role="status"></span></p><p>${T("Die Liste gilt für alle Bücher dieses Projekts, die dieses Kapitel haben. Die Datei bleibt auf Ihrem Server.")}</p>` : `<p>${T("Einlesen kann, wer die Vollständige Dokumentation bearbeiten darf.")}</p>`}</div>`;
  }
};
document.addEventListener("click", e => {
  const button = e.target.closest("[data-sbom]");
  if (!button) return;
  const pick = Object.assign(document.createElement("input"), { type: "file", accept: ".json,.lock,.txt,.toml" });
  pick.addEventListener("change", async () => {
    const said = text => { const p = document.querySelector("[data-sbom] + [role=status]"); if (p) p.textContent = text; };
    said(T("Wird eingelesen …"));
    try {
      const s = await (await Api.send("POST", Store.url("/sbom"), Api.form([["file", pick.files[0]]]))).json();
      await Store.poll();
      said(T("{a} Bestandteile eingelesen.", { a: s.count }));
    } catch (x) { said(x.text); }
  });
  pick.click();
});

/* Jedes Buch hat genau eine Working Version. Ein Release ist eine vollständige, eingefrorene Kopie davon.
   Der Server erstellt und schützt sie. Ihr Inhalt wird erst geholt, wenn jemand ein Release öffnet. */
const Versions = {
  loaded: {},   // id -> { content, look, changes } oder { error }
  releases: bookId => Object.values(Store.data.releases).filter(r => !bookId || r.book === bookId).sort((a, b) => a.n - b.n || (a.at < b.at ? -1 : 1)),
  color: b => `var(--book-${b.color})`,
  topic(t) { const tables = (t.tables || []).map(x => Tables.norm(x)); return { id: t.id, type: t.type, title: t.title, text: Markdown.paras(t.text), ...(tables.length && { tables }) }; },
  working(b) {
    const fill = t => {
      const e = Store.data.edits[t.id];
      const parts = t.id === `${b.id}-sbom` && Sbom.table(b);   // füllt docsi, steht nicht in edits
      return { ...this.topic({ ...t, title: e?.title?.trim() || t.title, text: e?.text || "", tables: [...(e?.tables || []), ...(parts ? [parts] : [])] }), edit: e, base: t.title, hint: t.hint, insert: t.insert };
    };
    return { ...b, color: this.color(b), chapters: b.chapters.map(c => ({ ...fill(c), ...(c.sections && { sections: c.sections.map(fill) }) })) };
  },
  // Release als Buch, null solange der Inhalt fehlt. key trennt seinen Chat von dem der Working Version
  // language: ohne Angabe die gewählte, falls es das Release darin gibt
  book(id, language = Languages.chosen) {
    const meta = Store.data.releases[id], f = this.loaded[id];
    return meta && f?.content ? this.frozen(meta, f, language) : null;
  },
  frozen(meta, f, language = "de") {
    const other = f.translations?.[language];
    if (other) f = { ...f, content: other.content, changes: other.changes, look: { ...f.look, audience: other.audience } };
    return { id: meta.book, language: other ? language : "de", key: `${meta.book}@${meta.id}`, color: this.color(meta), icon: meta.icon, title: f.content.title, cover: f.content.cover, layout: f.content.layout || null, abbr: f.content.abbr || [], concepts: f.content.concepts || null, sbom: f.content.sbom || null,
      chapters: f.content.chapters.map(c => ({ ...this.topic(c), ...(c.sections && { sections: c.sections.map(s => this.topic(s)) }) })),
      release: { ...meta, look: f.look, changes: f.changes, points: f.points } };
  },
  async load(id) {
    if (this.loaded[id] && !this.loaded[id].error) return this.loaded[id].wait;
    const get = async () => {
      try { this.loaded[id] = await Api.json("GET", Store.url(`/releases/${id}`)); } catch (e) { this.loaded[id] = { error: e.text }; }
      Store.emit();
    };
    this.loaded[id] = {};
    return this.loaded[id].wait = get();
  },
  changed: b => b.changed || Store.pending(),
  // Vergleich mit dem letzten Release: { c: Änderungen, old, now, stand, same }. c und old fehlen beim ersten Release
  async review(b) {
    await Store.flush(); await Store.poll();
    const r = await Api.json("GET", Store.url(`/books/${b.id}/changes`)), id = r.changes?.from.id;
    if (id) await this.load(id);
    if (id && !this.book(id, "de")) throw { text: this.loaded[id]?.error || T("Das letzte Release konnte nicht geladen werden.") };
    return { c: r.changes, stand: r.stand, same: r.same, old: id ? this.book(id, "de") : null, now: { ...Docs.books().find(x => x.id === b.id), cover: Covers.get(b.id) } };
  },
  // stand: der geprüfte Inhalt. Hat er sich geändert, lehnt der Server ab
  async freeze(b, note, stand, why) {
    await Store.flush();
    const r = await Api.json("POST", Store.url(`/books/${b.id}/releases`), { note, stand, why, brand: { name: MARKE.name, logo: MARKE.logo, image: Covers.STANDARD, ...(b.layout && { colors: Layout.standard() }) } });
    await Store.poll();
    return r;
  }
};

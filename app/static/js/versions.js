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
      return { ...this.topic({ ...t, title: e?.title?.trim() || t.title, text: e?.text || "", tables: e?.tables }), edit: e, base: t.title, hint: t.hint, insert: t.insert };
    };
    return { ...b, color: this.color(b), chapters: b.chapters.map(c => ({ ...fill(c), ...(c.sections && { sections: c.sections.map(fill) }) })) };
  },
  // Release als Buch, null solange der Inhalt fehlt. key trennt seinen Chat von dem der Working Version
  book(id) {
    const meta = Store.data.releases[id], f = this.loaded[id];
    if (!meta || !f?.content) return null;
    return { id: meta.book, key: `${meta.book}@${id}`, color: this.color(meta), icon: meta.icon, title: f.content.title, cover: f.content.cover,
      chapters: f.content.chapters.map(c => ({ ...this.topic(c), ...(c.sections && { sections: c.sections.map(s => this.topic(s)) }) })),
      release: { ...meta, look: f.look, changes: f.changes } };
  },
  async load(id) {
    if (this.loaded[id] && !this.loaded[id].error) return;
    this.loaded[id] = {};
    try { this.loaded[id] = await Api.json("GET", Store.url(`/releases/${id}`)); } catch (e) { this.loaded[id] = { error: e.text }; }
    Store.emit();
  },
  changed: b => b.changed || Store.pending(),
  async freeze(b, note) {
    await Store.flush();
    const r = await Api.json("POST", Store.url(`/books/${b.id}/releases`), { note, brand: { name: MARKE.name, logo: MARKE.logo, image: Covers.STANDARD } });
    await Store.poll();
    return r;
  }
};

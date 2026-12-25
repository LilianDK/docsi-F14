/* Verzeichnisse eines Buchs: Abbildungen, Tabellen und Abkürzungen. In der Working Version eine eigene Seite, im Release am Ende. */
const Lists = {
  current: null,   // Buch der offenen Seite
  parse: hash => /^verzeichnisse-([\w-]+)$/.exec(hash)?.[1] || null,
  // { figures, tables, abbr }, die ersten beiden als [{ nr, label, topic, key }]
  of(b) {
    const topics = b.chapters.flatMap(c => [c, ...(c.sections || [])]), figures = new Map();
    for (const t of topics) for (const x of Diagrams.ofTopic(t)) if (!figures.has(x)) figures.set(x, { label: Diagrams.caption(x, b), topic: t.id });
    return { figures: [...figures.values()].map((f, i) => ({ ...f, key: `fig-${i + 1}` })), abbr: b.abbr || [],
      tables: topics.flatMap(t => Tables.flow(t).filter(x => x.table).map(x => ({ label: Tables.label(x.table, Tables.number(b, t.id, x.n)), topic: t.id, key: `tab-${Tables.number(b, t.id, x.n)}` }))) };
  },
  any: b => { const l = Lists.of(b); return !!(l.figures.length || l.tables.length || l.abbr.length); },
  // tag: Ebene der Überschriften, link: Adresse eines Abschnitts
  html(b, tag, link) {
    const { esc } = Links, { figures, tables, abbr } = this.of(b);
    const list = (name, rows) => rows.length ? `<${tag}>${name}</${tag}><ol class="lists">${rows.map(r => `<li><a href="${esc(link(r.topic))}">${esc(r.label)}</a></li>`).join("")}</ol>` : "";
    return list("Abbildungen", figures) + list("Tabellen", tables)
      + (abbr.length ? `<${tag}>Abkürzungen</${tag}><dl class="lists">${abbr.map(a => `<div><dt>${esc(a.short)}</dt><dd>${esc(a.long)}${a.note ? `<p>${esc(a.note)}</p>` : ""}</dd></div>`).join("")}</dl>` : "");
  },
  draw() {
    const { $, esc, books, bookIcon } = Book, b = books().find(b => b.id === this.current), box = $("lists-body");
    if (!b) return;
    const html = `<p class="from">${bookIcon(b)}<span>${esc(b.title)}</span></p><h1 id="lists-title" tabindex="-1">Verzeichnisse</h1>
      <p class="intro">Nummern und Reihenfolge ergeben sich von selbst aus dem Buch.${b.level > 2 ? ' Abkürzungen pflegen Sie in der <a href="#woerter">Wortliste</a>, hier stehen nur die aus diesem Buch.' : ""}</p>
      ${this.html(b, "h2", id => `#${id}`) || "<p>Noch keine Abbildung, Tabelle oder Abkürzung.</p>"}`;
    if (box.dataset.html !== html) box.innerHTML = box.dataset.html = html;
  }
};

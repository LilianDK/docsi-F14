/* Verzeichnisse eines Buchs: Abbildungen, Tabellen und Abkürzungen. In der Working Version eine eigene Seite, im Release am Ende. */
const Lists = {
  current: null,   // Buch der offenen Seite
  parse: hash => /^verzeichnisse-([\w-]+)$/.exec(hash)?.[1] || null,
  // { figures, tables, abbr }, die ersten beiden als [{ nr, label, topic, key }]
  of(b) {
    const topics = b.chapters.flatMap(c => [c, ...(c.sections || [])]), figures = new Map();
    for (const t of topics) for (const x of Diagrams.ofTopic(t)) if (!figures.has(x)) figures.set(x, { label: Diagrams.caption(x, b), topic: t.id });
    return { figures: [...figures.values()].map((f, i) => ({ ...f, key: `fig-${i + 1}` })), abbr: b.abbr || [], terms: b.release ? Lists.terms(b.concepts, b.language) : [],
      tables: topics.flatMap(t => Tables.flow(t).filter(x => x.table).map(x => ({ label: Tables.label(x.table, Tables.number(b, t.id, x.n)), topic: t.id, key: `tab-${Tables.number(b, t.id, x.n)}` }))) };
  },
  // Eingefrorenes Begriffsmodell als Glossar mit Beziehungen: [{ name, short, note, links }]. Dasselbe in concepts.py, glossary()
  terms(model, language = "de") {
    if (!model) return [];
    const text = x => x[language] || x.de || Object.values(x)[0], names = Object.fromEntries(model.concepts.map(e => [e.id, text(e.texts).name])), ways = {};
    for (const x of model.links) {
      const verb = text(model.verbs[x.verb] || { de: { name: x.verb } });
      (ways[x.source] ||= []).push(`${verb.name} ${names[x.target]}`);
      if (verb.inverse) (ways[x.target] ||= []).push(`${verb.inverse} ${names[x.source]}`);
    }
    return model.concepts.map(e => ({ name: names[e.id], short: text(e.texts).short, note: text(e.texts).note, links: ways[e.id] || [] })).sort((a, b) => a.name.localeCompare(b.name, "de"));
  },
  any: b => { const l = Lists.of(b); return !!(l.figures.length || l.tables.length || l.abbr.length); },
  // tag: Ebene der Überschriften, link: Adresse eines Abschnitts
  html(b, tag, link) {
    const { esc } = Links, { figures, tables, abbr, terms } = this.of(b);
    const list = (name, rows) => rows.length ? `<${tag}>${name}</${tag}><ol class="lists">${rows.map(r => `<li><a href="${esc(link(r.topic))}">${esc(r.label)}</a></li>`).join("")}</ol>` : "";
    return list(T.d("Abbildungen"), figures) + list(T.d("Tabellen"), tables)
      + (abbr.length ? `<${tag}>${T.d("Abkürzungen")}</${tag}><dl class="lists">${abbr.map(a => `<div><dt>${esc(a.short)}</dt><dd>${esc(a.long)}${a.note ? `<p>${esc(a.note)}</p>` : ""}</dd></div>`).join("")}</dl>` : "")
      + (terms.length ? `<${tag}>${T.d("Begriffe")}</${tag}><dl class="lists glossary">${terms.map(e => `<div><dt>${esc(e.name)}${e.short ? ` <span class="meta">${esc(e.short)}</span>` : ""}</dt><dd>${esc(e.note)}${e.links.length ? `<p class="meta">${esc(e.links.join(", "))}</p>` : ""}</dd></div>`).join("")}</dl>` : "");
  },
  draw() { const b = Book.books().find(b => b.id === this.current); if (b) Languages.in(b, () => this.show(b)); },
  show(b) {
    const { $, esc, bookIcon } = Book, box = $("lists-body");
    const wrap = html => html && `<div${T.doc}>${html}</div>`;
    const html = `<p class="from">${bookIcon(b)}<span${T.doc}>${esc(b.title)}</span></p><h1 id="lists-title" tabindex="-1">${T("Verzeichnisse")}</h1>
      <p class="intro">${T("Nummern und Reihenfolge ergeben sich von selbst aus dem Buch.")}${b.level > 2 ? ` ${T("Abkürzungen pflegen Sie in der {a}, hier stehen nur die aus diesem Buch.", { a: `<a href="#woerter">${T("Wortliste")}</a>` })}` : ""}</p>
      ${wrap(this.html(b, "h2", id => `#${id}`)) || `<p>${T("Noch keine Abbildung, Tabelle oder Abkürzung.")}</p>`}`;
    if (box.dataset.html !== html) box.innerHTML = box.dataset.html = html;
  }
};

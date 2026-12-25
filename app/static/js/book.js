/* Das offene Buch: was gerade gezeigt wird (S) und wie man Kapitel, Abschnitte und Kommentare findet.
   Darauf bauen notes.js, chapter.js und books.js auf. */
const S = {
  view: "docs", current: null, section: null, editing: false,   // Seite, Kapitel, Abschnitt, wird gerade geschrieben
  commenting: null,   // offenes Kommentarfeld: { topic, anchor, parent }
  active: null,       // angeklickter Kommentar
  goal: null          // Kommentar, zu dem nach dem Kapitelwechsel gesprungen wird
};
const Book = (() => {
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const store = {
    get(k) { try { return localStorage.getItem("docsi-" + k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem("docsi-" + k, v); } catch {} }
  };

  // Form aus design/zeichnungen.js, Farbe je Buch aus design/theme.css
  const bookIcon = b => `<svg class="book-icon" viewBox="${BUCH.viewBox}" fill="${b.color}" aria-hidden="true"><path d="${BUCH.form}"/></svg>`;
  const when = (at, locale = T.locale) => new Date(at).toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });

  const books = () => Store.books.map(b => Languages.shown(Versions.working(b)));
  const find = id => {
    for (const b of books()) for (const [i, c] of b.chapters.entries()) {
      if (c.id === id) return { b, i, c };
      if (c.sections?.some(s => s.id === id)) return { b, i, c, sec: id };
    }
  };
  // Nummern ergeben sich aus der Reihenfolge in app/book_template.py: 1, 1.1, 1.2 …
  const num = (b, c, s) => { const n = b.chapters.indexOf(c) + 1; return s ? `${n}.${c.sections.indexOf(s) + 1}` : `${n}`; };
  const topic = id => { const f = find(id); return f && { b: f.b, t: f.sec ? f.c.sections.find(s => s.id === f.sec) : f.c }; };

  const comments = topic => Object.entries(Store.data.comments).filter(([, k]) => k.topic === topic).map(([id, k]) => ({ id, ...k })).sort((a, b) => a.at < b.at ? -1 : 1);
  // Hauptkommentare mit ihren Antworten. Fehlt der Hauptkommentar, steht die Antwort für sich
  const threads = topic => {
    const all = comments(topic), root = k => !all.some(p => p.id === k.parent);
    return all.filter(root).map(k => ({ ...k, replies: all.filter(a => a.parent === k.id) }));
  };
  const openNotes = c => [c, ...(c.sections || [])].reduce((n, t) => n + threads(t.id).filter(k => !k.done).length, 0);
  return { $, esc, store, bookIcon, when, books, find, num, topic, threads, openNotes };
})();

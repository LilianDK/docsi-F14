/* Stand des offenen Projekts im Browser. Der Server schickt nur, was dieses Konto sehen darf, und prüft jedes Recht selbst.
   Eigene Änderungen gelten hier sofort und gehen kurz danach zum Server. Neues von anderen wird alle paar Sekunden geholt.
   Sammlungen: audiences (Zielgruppen), edits (Überschrift, Text, Tabellen je Abschnitt), comments, covers (Deckblatt je Buch), layouts (Layout je Buch mit eigener Gliederung), releases,
   terms (Wortliste) */
const Store = {
  ready: false, error: "", saving: 0,
  MAX_TEXT: 200000,              // Zeichen je Abschnitt, wie in app/api/writing.py
  me: null, project: null,       // Konto; { id, name, source } des offenen Projekts
  books: [], people: {},
  data: { audiences: {}, edits: {}, comments: {}, covers: {}, layouts: {}, releases: {}, terms: {} },
  clashes: {},                   // Abschnitt -> { theirs }: beide haben dieselbe Stelle geändert
  listeners: [],
  emit() { for (const f of this.listeners) f(); },
  canWrite() { return this.ready; },
  level(book) { return this.books.find(b => b.id === book)?.level || 0; },   // 1 Releases lesen, 2 lesen und kommentieren, 3 bearbeiten
  canEdit(book) { return this.ready && this.level(book) > 2; },
  url: more => `projects/${Store.project.id}${more}`,
  // Bild eines Buchs. „kern@<Projekt>“ meint das Buch eines anderen Projekts, sonst gilt das offene
  picture(book, file) { const [id, home = Store.project.id] = book.split("@"); return `projects/${home}/books/${id}/images/${file}`; },
  newId: () => Api.id(16),
  status() { return this.error || (this.saving ? T("Speichert …") : T("Gespeichert")); }
};
{
  const queue = new Map(), snaps = {}, same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const FIELDS = { edits: ["title", "text", "tables"], covers: ["title", "subtitle", "org", "contact", "level", "text", "image", "logo", "hide"],
    layouts: ["size", "landscape", "top", "right", "bottom", "left", "columns", "gap", "text", "accent", "tint", "paper", "heading_font", "text_font", "body_size", "heading_size", "title_size", "line", "header", "footer", "numbers", "background", "logo", "blocks"] };
  let etag = "", timer, writes = 0;

  const ROUTES = {
    edits: async (id, v, rev) => {
      if (v.text?.length > Store.MAX_TEXT) throw { status: 413, text: T("Der Abschnitt ist mit {a} Zeichen zu lang, möglich sind {b}. Bitte auf mehrere Abschnitte verteilen. Ihr Text bleibt hier stehen, solange die Seite offen ist.", { a: v.text.length.toLocaleString(T.locale), b: Store.MAX_TEXT.toLocaleString(T.locale) }) };
      return Api.json("PUT", Store.url(`/topics/${id}`), { title: v.title || "", text: v.text || "", tables: v.tables || [], rev });
    },
    covers: async (id, v, rev) => { const { rev: _, ...settings } = v, r = await Api.json("PUT", Store.url(`/books/${id}/cover`), { settings, rev }); return { ...r.settings, rev: r.rev }; },
    layouts: async (id, v, rev) => { const { rev: _, ...settings } = v, r = await Api.json("PUT", Store.url(`/books/${id}/layout`), { settings, rev }); return { ...r.settings, rev: r.rev }; },
    comments: async (id, v, old) => { if (!v) await Api.send("DELETE", Store.url(`/comments/${id}`)); else if (old) await Api.send("PATCH", Store.url(`/comments/${id}`), { done: v.done }); else { const { topic, text, language, parent, quote, before, after, start } = v; await Api.send("POST", Store.url("/comments"), { id, topic, text, language, parent, quote, before, after, start }); } },
    terms: async (id, v) => { await Api.send(v ? "PUT" : "DELETE", Store.url(`/terms/${id}`), v || undefined); },
    audiences: async (id, v) => { await Api.send(v.removed ? "DELETE" : "PUT", `audiences/${id}`, v.removed ? undefined : { name: v.name, description: v.desc, form: v.form || "" }); }
  };

  // Eigene, noch nicht bestätigte Änderungen haben Vorrang vor dem Stand vom Server
  function apply(c) {
    const next = { ...snaps[c] };
    for (const q of queue.values()) if (q.c === c) { if (q.value) next[q.id] = q.value; else delete next[q.id]; }
    Store.data[c] = next;
  }
  // Je Feld gilt, wer es geändert hat. Haben beide dasselbe Feld geändert, muss jemand entscheiden
  function merge(c, base = {}, mine, theirs) {
    const out = { ...theirs }; let clash = false;
    for (const f of FIELDS[c]) {
      if (same(mine[f], base[f])) continue;
      if (!same(theirs[f], base[f]) && !same(theirs[f], mine[f])) clash = true;
      out[f] = mine[f];
    }
    return { out, clash };
  }
  async function send(key) {
    const q = queue.get(key);
    if (!q || q.busy || q.held) return;
    clearTimeout(q.timer);
    const { c, id, value } = q, base = snaps[c]?.[id], rev = FIELDS[c] ? q.base?.rev || 0 : base;
    q.busy = true; Store.saving++; writes++; Store.emit();
    try {
      const saved = await ROUTES[c](id, value, rev);
      Store.error = "";
      if (value) (snaps[c] ||= {})[id] = saved || value; else delete snaps[c]?.[id];
      q.base = snaps[c]?.[id]; q.tries = 0;
      if (q.value === value) queue.delete(key);
    } catch (e) {
      if (e.status === 409 && e.current) {
        const theirs = c === "covers" || c === "layouts" ? { ...e.current.settings, rev: e.current.rev } : e.current, m = merge(c, q.base, q.value, theirs);
        (snaps[c] ||= {})[id] = theirs;
        if (m.clash && c === "edits") { q.held = true; Store.clashes[id] = { theirs }; } else { q.value = m.out; q.base = theirs; }
      } else if (e.status === 0 || e.status === 401 || e.status >= 500) {   // später noch einmal, nichts geht verloren
        Store.error = e.status === 401 ? T("Abgemeldet. Ihre letzte Änderung wird nach dem Anmelden gespeichert.") : T("Noch nicht gespeichert, der Server antwortet nicht. Wird gleich wiederholt.");
        q.tries = (q.tries || 0) + 1; q.wait = Math.min(30000, 2000 * q.tries);
      } else {
        // Der Server nimmt die Änderung so nicht an. Geschriebenes bleibt trotzdem stehen, der nächste Versuch kommt mit der nächsten Änderung
        Store.error = T("Nicht gespeichert. {a}", { a: e.text });
        if (FIELDS[c]) { q.tries = 1; q.stuck = q.value; } else queue.delete(key);
      }
    }
    q.busy = false; Store.saving--; writes++;
    apply(c);
    if (queue.has(key) && !q.held && q.stuck !== q.value) q.timer = setTimeout(send, q.wait || 0, key);
    q.wait = 0;
    Store.emit();
    if (!queue.size) poll();
  }
  // value = null löscht. delay fasst schnelles Tippen zusammen
  Store.put = (c, id, value, delay = 0) => {
    if (!Store.canWrite()) return;
    const key = `${c}/${id}`, q = queue.get(key) || { c, id, base: snaps[c]?.[id] };
    q.value = value; queue.set(key, q); apply(c);
    clearTimeout(q.timer); if (!q.busy) q.timer = setTimeout(send, delay, key);
  };
  Store.pending = () => queue.size > 0;
  // Alles Offene jetzt speichern. Wirft, wenn etwas nicht gespeichert werden konnte
  Store.flush = async () => {
    for (let n = 0; queue.size && n < 100; n++) {
      if ([...queue.values()].some(q => q.held)) throw { text: T("Erst entscheiden, welcher Text gilt. Zwei Personen haben dieselbe Stelle geändert.") };
      if ([...queue.values()].some(q => q.tries)) throw { text: Store.error };
      for (const k of queue.keys()) send(k);
      await new Promise(r => setTimeout(r, 50));
    }
    if (queue.size || Store.error) throw { text: Store.error || T("Das Speichern dauert zu lange. Bitte noch einmal versuchen.") };
  };
  // Beide haben dieselbe Stelle geändert: meinen Text behalten oder den anderen nehmen
  Store.decide = (id, mine) => {
    const key = `edits/${id}`, q = queue.get(key), theirs = Store.clashes[id]?.theirs;
    delete Store.clashes[id];
    if (!q || !theirs) return;
    q.held = false;
    if (mine) { q.value = merge("edits", q.base, q.value, theirs).out; q.base = theirs; send(key); }
    else { queue.delete(key); apply("edits"); }
    Store.emit();
  };
  addEventListener("beforeunload", e => { if (queue.size) { for (const k of queue.keys()) send(k); e.preventDefault(); } });

  async function poll() {
    clearTimeout(timer);
    if (!Store.project || !Store.me) return;
    const id = Store.project.id, before = writes;
    let fresh = false;
    try {
      const [r, users] = await Promise.all([Api.send("GET", `projects/${id}`, undefined, { headers: { "If-None-Match": etag } }), Store.me.admin ? Api.json("GET", "audiences") : []]);
      const state = r.status === 304 ? null : await r.json();
      // Wurde inzwischen etwas gespeichert, ist diese Antwort vielleicht schon veraltet
      if (before === writes && Store.project?.id === id) {
        const list = Object.fromEntries(users.map(u => [u.id, { name: u.name, desc: u.description, form: u.form, order: u.position }]));
        if (!same(list, snaps.audiences)) { snaps.audiences = list; apply("audiences"); fresh = true; }
        if (state) {
          etag = r.headers.get("ETag") || "";
          Store.project = { id, name: state.name, source: state.source, drafts: state.drafts, tasks: state.tasks };
          Store.books = state.books; Store.people = state.people;
          Object.assign(snaps, { edits: state.edits, comments: state.comments, covers: Object.fromEntries(state.books.map(b => [b.id, { ...b.cover.settings, rev: b.cover.rev }])), layouts: Object.fromEntries(state.books.filter(b => b.layout).map(b => [b.id, { ...b.layout.settings, rev: b.layout.rev }])), releases: Object.fromEntries(state.releases.map(r => [r.id, r])), terms: state.terms || {} });
          for (const c of ["edits", "comments", "covers", "layouts", "releases", "terms"]) apply(c);
          fresh = true;
        }
        if (!Store.ready || Store.offline) { Store.ready = true; Store.offline = false; Store.error = ""; fresh = true; }
      }
    } catch (e) {
      if (e.status === 404) return Session.gone();
      if (e.status !== 401) { Store.offline = true; Store.error ||= T("Der Server antwortet nicht."); fresh = true; }
    }
    if (fresh) Store.emit();
    timer = setTimeout(poll, document.hidden ? 60000 : 4000);
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
  Store.poll = poll;
  Store.open = project => { Store.project = project; etag = ""; return poll(); };
}

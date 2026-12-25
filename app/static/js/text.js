/* Texte der Oberfläche. T("… {n} …", { n: 3 }) setzt Werte ein. Geschrieben wird deutsch, die englischen Texte stehen in js/en.js.
   Umgeschaltet wird unter „Mehr“, je Browser. Unabhängig davon ist die Sprache eines Buchs: T.d("Tabelle") richtet sich nach ihr. */
const T = (text, values = {}) => (T.words[text] || text).replace(/\{(\w+)\}/g, (all, key) => values[key] ?? all);
T.language = "de";
T.locale = "de-DE";
T.words = {};             // deutscher Text -> Text in der gewählten Sprache
T.german = (text, values = {}) => text.replace(/\{(\w+)\}/g, (all, key) => values[key] ?? all);
T.book = "de";           // Sprache des Buchs, das gerade gezeichnet wird
const LOCALES = { de: "de-DE", en: "en-GB" };
T.wordsOf = code => code === "de" ? {} : T.english;
// Feste Wörter der Dokumentation, zum Beispiel „Tabelle“ in „Tabelle 3: Ports“
T.d = (text, values = {}) => T.german(T.wordsOf(T.book)[text] || text, values);
T.day = at => new Date(at).toLocaleDateString(LOCALES[T.book], { dateStyle: "medium" });
// Zeichnen für ein Buch in dieser Sprache. T.doc sagt Vorleseprogrammen, wie sie es sprechen. make darf nicht warten
T.inBook = (code, make) => {
  const { book, doc } = T;
  Object.assign(T, { book: code, doc: code === T.language ? "" : ` lang="${code}"` });
  try { return make(); } finally { Object.assign(T, { book, doc }); }
};
// Für alles, was die App verlässt: Darin ist jeder Text in der Sprache des Buchs, egal wie die Oberfläche eingestellt ist. make darf nicht warten
T.inExport = (code, make) => {
  const { language, locale, words, doc, book } = T;
  Object.assign(T, { language: code, locale: LOCALES[code], words: T.wordsOf(code), doc: "", book: code });
  try { return make(); } finally { Object.assign(T, { language, locale, words, doc, book }); }
};
{
  let patterns = null;
  // Fertiger Satz vom Server: Werte stehen schon darin, deshalb zählt das Muster aus js/en.js
  T.said = text => {
    if (!text || T.language === "de") return text;
    if (T.words[text]) return T.words[text];
    patterns ??= Object.keys(T.words).filter(k => /\{\w+\}/.test(k) && k.replace(/\{\w+\}/g, "").length > 4).sort((a, b) => b.length - a.length)
      .map(k => [new RegExp(`^${k.split(/\{\w+\}/).map(s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("([^]*?)")}$`), k, k.match(/\{\w+\}/g).map(x => x.slice(1, -1))]);
    for (const [re, key, names] of patterns) { const m = re.exec(text); if (m) return T(key, Object.fromEntries(names.map((name, i) => [name, T.said(m[i + 1])]))); }
    return text;
  };
  // Alle Übersetzungen einer Sprache einsetzen, auch in den festen Text der Seite
  T.use = (language, locale, words) => {
    Object.assign(T, { language, locale, words }); patterns = null;
    const put = s => s.trim() && words[s.trim()] ? s.replace(s.trim(), () => words[s.trim()]) : s;
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, n => n.nodeName === "SCRIPT" ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (n.nodeType === Node.TEXT_NODE) { if (put(n.data) !== n.data) n.data = put(n.data); continue; }
      for (const a of ["aria-label", "title", "placeholder", "alt"]) if (n.hasAttribute(a)) n.setAttribute(a, put(n.getAttribute(a)));
    }
    document.documentElement.lang = language;
  };
}

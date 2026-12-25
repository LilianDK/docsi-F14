/* Texte der Oberfläche. T("… {n} …", { n: 3 }) setzt Werte ein. Geschrieben wird deutsch, die englischen Texte stehen in js/en.js.
   Umgeschaltet wird unter „Mehr“, je Browser. Deutsch bleibt, was zur Dokumentation gehört: Kapitel, Texte, PDF und Export. */
const T = (text, values = {}) => (T.words[text] || text).replace(/\{(\w+)\}/g, (all, key) => values[key] ?? all);
T.language = "de";
T.locale = "de-DE";
T.words = {};             // deutscher Text -> Text in der gewählten Sprache
T.german = (text, values = {}) => text.replace(/\{(\w+)\}/g, (all, key) => values[key] ?? all);
// Für alles, was die App verlässt: Darin steht jeder Text deutsch, auch bei englischer Oberfläche. make darf nicht warten
T.inGerman = make => {
  const { language, locale, words, doc } = T;
  Object.assign(T, { language: "de", locale: "de-DE", words: {}, doc: "" });
  try { return make(); } finally { Object.assign(T, { language, locale, words, doc }); }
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

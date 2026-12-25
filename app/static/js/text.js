/* Texte der Oberfläche. T("… {n} …", { n: 3 }) setzt Werte ein. Neue Texte immer hierüber, damit es sie später auch auf Englisch gibt. */
const T = (text, values = {}) => (T.words[text] || text).replace(/\{(\w+)\}/g, (all, key) => values[key] ?? all);
T.words = {};   // deutscher Text -> Text in der gewählten Sprache

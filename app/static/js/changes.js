/* Änderungen eines Release gegenüber dem vorherigen. Verglichen wird auf dem Server (changes.py), das Ergebnis ist mit eingefroren:
   { from, title, cover, abbr, concepts, summary, list }, list = [{ id, nr, title, was, kinds, lines }], lines = Absätze aus Stücken { op: "" | "del" | "ins", t }.
   null = erstes Release. */
const Changes = {
  // „2 neu, 1 geändert“ vom Server in der Sprache der Oberfläche
  counted: summary => (summary || "").replace(/(\d+) ([^,]+)/g, (all, n, kind) => `${n} ${T(kind)}`),
  KINDS: { neu: "Neu", geaendert: "Geändert", umbenannt: "Umbenannt", verschoben: "Verschoben", nummer: "Nur neue Nummer", entfallen: "Entfallen" },
  // „Begriffsmodell: neu Port, Server.“ Dasselbe in changes.py. say: T für den Bildschirm, im PDF bleibt es deutsch wie das Dokument
  concepts: (c, say = T.german) => `${say("Begriffsmodell")}: ${[["neu", "neu"], ["geaendert", "geändert"], ["entfallen", "entfallen"]].filter(([k]) => c[k].length).map(([k, w]) => `${say(w)} ${c[k].slice(0, 12).join(", ")}${c[k].length > 12 ? ` ${say("und {a} weitere", { a: c[k].length - 12 })}` : ""}`).join("; ") || say("Bezeichnungen geändert")}.`,
  of: id => Versions.loaded[id]?.changes ?? null
};

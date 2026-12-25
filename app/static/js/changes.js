/* Änderungen eines Release gegenüber dem vorherigen. Verglichen wird auf dem Server (changes.py), das Ergebnis ist mit eingefroren:
   { from, title, cover, abbr, concepts, summary, list }, list = [{ id, nr, title, was, kinds, lines }], lines = Absätze aus Stücken { op: "" | "del" | "ins", t }.
   null = erstes Release. */
const Changes = {
  KINDS: { neu: "Neu", geaendert: "Geändert", umbenannt: "Umbenannt", verschoben: "Verschoben", nummer: "Nur neue Nummer", entfallen: "Entfallen" },
  // „Begriffsmodell: neu Port, Server.“ Dasselbe in changes.py
  concepts: c => `Begriffsmodell: ${[["neu", "neu"], ["geaendert", "geändert"], ["entfallen", "entfallen"]].filter(([k]) => c[k].length).map(([k, w]) => `${w} ${c[k].slice(0, 12).join(", ")}${c[k].length > 12 ? ` und ${c[k].length - 12} weitere` : ""}`).join("; ") || "Bezeichnungen geändert"}.`,
  of: id => Versions.loaded[id]?.changes ?? null
};

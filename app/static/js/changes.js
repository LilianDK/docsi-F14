/* Änderungen eines Release gegenüber dem vorherigen. Verglichen wird auf dem Server (changes.py), das Ergebnis ist mit eingefroren:
   { from, title, cover, abbr, summary, list }, list = [{ id, nr, title, was, kinds, lines }], lines = Absätze aus Stücken { op: "" | "del" | "ins", t }.
   null = erstes Release. */
const Changes = {
  KINDS: { neu: "Neu", geaendert: "Geändert", umbenannt: "Umbenannt", verschoben: "Verschoben", nummer: "Nur neue Nummer", entfallen: "Entfallen" },
  of: id => Versions.loaded[id]?.changes ?? null
};

/* Änderungen eines Release gegenüber dem vorherigen. Verglichen wird auf dem Server (changes.py), das Ergebnis ist mit eingefroren:
   { from, title, cover, abbr, concepts, summary, list }, list = [{ id, nr, title, was, kinds, lines }], lines = Absätze aus Stücken { op: "" | "del" | "ins", t }.
   null = erstes Release. */
const Changes = {
  // Geänderter Absatz für PDF und Website: Statt des Quelltexts eines Diagramms steht dort, welche Abbildung es ist
  readable(line) {
    if (!/^\s*(`{3,}|~{3,})\s*(mermaid|bild)\b/.test(line.map(s => s.t).join(""))) return line;
    const now = line.every(s => s.op === "del") ? line : line.filter(s => s.op !== "del"), same = line.every(s => s.op === line[0].op);
    const { title } = Diagrams.parse(now.map(s => s.t).join("").replace(/^.*\n/, "").replace(/\n?\s*(`{3,}|~{3,})\s*$/, ""));
    return [{ op: same ? line[0].op : "", t: `Abbildung${title ? `: ${title}` : ""}${same ? "" : " (geändert)"}` }];
  },
  // „2 neu, 1 geändert“ vom Server in der Sprache der Oberfläche
  counted: summary => (summary || "").replace(/(\d+) ([^,]+)/g, (all, n, kind) => `${n} ${T(kind)}`),
  KINDS: { neu: "Neu", geaendert: "Geändert", umbenannt: "Umbenannt", verschoben: "Verschoben", nummer: "Nur neue Nummer", entfallen: "Entfallen" },
  // „Begriffsmodell: neu Port, Server.“ Dasselbe in changes.py. say: T für den Bildschirm, im PDF bleibt es deutsch wie das Dokument
  concepts: (c, say = T.german) => `${say("Begriffsmodell")}: ${[["neu", "neu"], ["geaendert", "geändert"], ["entfallen", "entfallen"]].filter(([k]) => c[k].length).map(([k, w]) => `${say(w)} ${c[k].slice(0, 12).join(", ")}${c[k].length > 12 ? ` ${say("und {a} weitere", { a: c[k].length - 12 })}` : ""}`).join("; ") || say("Bezeichnungen geändert")}.`,
  of: id => Versions.loaded[id]?.changes ?? null
};

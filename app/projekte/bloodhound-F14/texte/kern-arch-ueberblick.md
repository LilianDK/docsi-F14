bloodhound liest Besprechungsprotokolle und findet darin Ergebnisse: Entscheidungen, Annahmen, Risiken, Anforderungen, Aufgaben und offene Probleme. Die App ordnet sie Themen zu und zeigt sie auf einer Zeitachse. Widersprüche und Wiederholungen zwischen Besprechungen hebt sie hervor. Die Auswertung übernimmt ein lokales Sprachmodell (LLM).

Beschrieben ist Version 0.2.1. Die Oberfläche ist englisch.

**Zum System gehören**

- die Oberfläche (UI) mit vier Ansichten
- die Schnittstelle (API), die alle Daten ändert und das Sprachmodell aufruft
- Prompts und Definitionen als Textdateien

**Nicht zum System gehören**

- der Server mit dem Sprachmodell, bei Docker Compose liegt Ollama bei
- docsi, dorthin lassen sich Ergebnisse senden
- ein eigener Dienst zum Auslesen von Text und Langfuse, beides ist optional

**Grenzen**

- Eingebaut ist nur das Lesen von HTML-Dateien, zum Beispiel aus Confluence.
- Vom Text eines Dokuments gehen höchstens 20.000 Zeichen an das Sprachmodell. Was dahinter steht, wertet die App nicht aus.
- Die App nennt sich selbst einen Prototyp.

Vom Protokoll zur Zeitachse:

```mermaid
flowchart LR
    accTitle: Vom Protokoll zur Zeitachse
    accDescr: Ein Dokument wird abgelegt und sein Text ausgelesen. Das Sprachmodell nennt Themen und prüft, ob es ein Besprechungsprotokoll ist. Wenn ja, sucht es Ergebnisse. Danach entsteht eine Zusammenfassung. Zum Schluss vergleicht das Modell alle Ergebnisse und die Zeitachse zeigt sie.
    a([Dokument]) --> b[Original ablegen,<br/>Text auslesen]
    b --> c[Themen finden]
    c --> d{Protokoll einer<br/>Besprechung?}
    d -- ja --> e[Ergebnisse mit<br/>Zitat suchen]
    d -- nein --> f[Zusammenfassen]
    e --> f
    f --> g[Alle Ergebnisse<br/>vergleichen]
    g --> h([Zeitachse und<br/>Widersprüche])
```

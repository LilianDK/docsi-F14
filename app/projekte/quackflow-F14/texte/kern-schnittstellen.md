[Tabelle 1]

> [!hinweis]
> Der Text jedes Dokuments geht an das Sprachmodell. Liegt es nicht im eigenen Netz, verlassen die Daten das eigene Netz. Mit der Methode „Keine KI“ bleibt der Text in der App.

So läuft die Auswertung eines Dokuments ab:

```mermaid
sequenceDiagram
    accTitle: Ein Dokument auswerten
    accDescr: Der Browser sendet das PDF an die App. Die App holt den Text vom Extractor und fragt das Sprachmodell. Mit den Fundstellen lässt sie das PDF markieren. Der Browser zeigt Tabelle und markiertes PDF. Auf Klick erzeugt die App die Excel-Datei.
    participant B as Browser
    participant A as App
    participant E as Extractor
    participant L as Sprachmodell
    B->>A: PDF
    A->>E: PDF
    E-->>A: Text je Seite
    A->>L: Text und Variablen
    L-->>A: Werte und Fundstellen
    A->>E: Fundstellen
    E-->>A: Markiertes PDF
    A-->>B: Werte und markiertes PDF
    B->>A: Excel anfordern
    A-->>B: Excel-Datei
```

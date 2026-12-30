[Tabelle 1]

> [!hinweis]
> Hochgeladene Dokumente und eingegebene Texte gehen an das Sprachmodell.

So liest die App ein Dokument aus:

```mermaid
sequenceDiagram
    accTitle: Dokument auslesen
    accDescr: Der Browser sendet die Datei an die App. Die App liest den Text und fragt das Sprachmodell. Sie antwortet mit Vorschlägen für die Felder. Erst nach der Prüfung speichert die Person die Referenz.
    participant B as Browser
    participant H as hornet-ARC
    participant L as Sprachmodell
    participant D as SQLite
    B->>H: Datei
    H->>H: Text lesen
    H->>L: Text
    L-->>H: Werte als JSON
    H-->>B: Vorschläge, nichts gespeichert
    B->>H: Referenz nach „Speichern“
    H->>D: Ablegen
```

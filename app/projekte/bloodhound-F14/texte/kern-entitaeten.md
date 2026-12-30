[Tabelle 1]

```mermaid
erDiagram
    accTitle: Datenmodell von bloodhound
    accDescr: Ein Dokument hat höchstens eine Besprechung und beliebig viele Ergebnisse. Ein Befund verbindet mindestens zwei Ergebnisse. Eine Übertragung gehört zu einem Ergebnis und einem docsi-Projekt.
    DOKUMENT ||--o| BESPRECHUNG : "ist"
    DOKUMENT ||--o{ ERGEBNIS : "enthält"
    BEFUND }o--|{ ERGEBNIS : "verbindet mindestens zwei"
    ERGEBNIS ||--o{ UEBERTRAGUNG : "hat"
    DOCSI-PROJEKT ||--o{ UEBERTRAGUNG : "erhält"
```

Wird ein Dokument gelöscht, verschwinden Original, Text, Besprechung, Ergebnisse und Übertragungsstand. Ein Befund entfällt, wenn weniger als zwei Ergebnisse übrig bleiben. In docsi ändert das Löschen nichts.

**Arten von Ergebnissen**

[Tabelle 2]

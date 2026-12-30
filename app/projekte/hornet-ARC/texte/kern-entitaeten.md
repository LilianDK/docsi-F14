[Tabelle 1]

```mermaid
erDiagram
    accTitle: Datenmodell von hornet-ARC
    accDescr: Eine Referenz hat genau einen KRITIS-Sektor und eine Klassifizierung. Sie kann mehrere Themen haben. Die drei Listen sind fest im Code hinterlegt.
    REFERENZ }o--|| SEKTOR : "gehört zu"
    REFERENZ }o--|| KLASSIFIZIERUNG : "ist eingestuft"
    REFERENZ }o--o{ THEMA : "behandelt"
```

Sektoren, Klassifizierungen und Themen sind keine Tabellen. Sie stehen in `app/labels.py` und in `app/static/js/config.js`.

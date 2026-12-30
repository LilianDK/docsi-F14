[Tabelle 1]

```mermaid
erDiagram
    accTitle: Datenmodell von leaper-ARC
    accDescr: Ein Geschäftspartner hat Dokumente und Notizen. Zwei Geschäftspartner können über eine Beteiligung als Mutter und Tochter verbunden sein. Attribute legen fest, welche Werte ein Partner hat. Ein Thema des Radars kann in Korrekturen stehen.
    PARTNER ||--o{ DOKUMENT : "hat"
    PARTNER ||--o{ NOTIZ : "hat"
    PARTNER ||--o{ BETEILIGUNG : "ist Mutter"
    PARTNER ||--o{ BETEILIGUNG : "ist Tochter"
    ATTRIBUT }o--o{ PARTNER : "beschreibt"
    PARTNER ||--o{ KORREKTUR : "hat"
    THEMA |o--o{ KORREKTUR : "Ziel"
```

Die Werte eines Partners stehen als JSON in einem Feld. Schlüssel ist die Kennung des Attributs.

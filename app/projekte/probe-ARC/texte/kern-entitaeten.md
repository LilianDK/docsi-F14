[Tabelle 1]

```mermaid
erDiagram
    accTitle: Datenmodell von probe-ARC
    accDescr: Ein Opportunity File enthält Absätze der Unterlagen, Teile der Anatomie, Werte auf dem Deckblatt, Antworten zum Fragenkatalog, Einträge der Arbeitsliste und Risiken. Teile verweisen auf Absätze und enthalten Bieterfragen. Eine Organisation hat Dokumente mit Einwänden.
    OPPORTUNITY-FILE ||--|{ ABSATZ : "Unterlagen"
    OPPORTUNITY-FILE ||--o{ TEIL : "RFx-Anatomie"
    TEIL }o--o{ ABSATZ : "stützt sich auf"
    TEIL ||--o{ BIETERFRAGE : "enthält"
    OPPORTUNITY-FILE ||--o{ DECKBLATTWERT : "enthält"
    OPPORTUNITY-FILE ||--o{ ANTWORT : "enthält"
    OPPORTUNITY-FILE ||--o{ PRUEFSTELLE : "Arbeitsliste"
    OPPORTUNITY-FILE ||--o{ RISIKO : "Risikokatalog"
    ORGANISATION ||--|{ LEGAL-DOKUMENT : "hat"
    LEGAL-DOKUMENT ||--|{ EINWAND : "enthält"
```

Wird ein Opportunity File gelöscht, verschwindet sein ganzer Ordner mit allen Notizen. Ein abgelegter Management-Bericht bleibt bestehen.

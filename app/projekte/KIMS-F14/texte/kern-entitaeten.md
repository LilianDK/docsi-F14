[Tabelle 1]

```mermaid
erDiagram
    accTitle: Datenmodell von KIMS-F14
    accDescr: Eine KI-Anwendung hat Dokumentationskapitel, Datensätze, SBOMs und Risikoprüfungen. Eine SBOM enthält Bestandteile. Eine Maßnahme gehört zu einer Anwendung und wirkt gegen Risiken. Ein Katalogeintrag kann zu mehreren Anwendungen gehören.
    ANWENDUNG ||--o{ KAPITEL : "hat"
    ANWENDUNG ||--o{ DATENSATZ : "hat"
    ANWENDUNG ||--o{ SBOM : "hat"
    SBOM ||--o{ BESTANDTEIL : "enthält"
    ANWENDUNG ||--o{ RISIKOPRUEFUNG : "bewertet"
    ANWENDUNG ||--o{ MASSNAHME : "hat"
    MASSNAHME }o--o{ RISIKOPRUEFUNG : "wirkt gegen"
    KATALOGEINTRAG }o--o{ ANWENDUNG : "genutzt von"
```

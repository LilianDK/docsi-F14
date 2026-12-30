[Tabelle 1]

```mermaid
erDiagram
    accTitle: Datenmodell von quackflow-F14
    accDescr: Ein Arbeitsbereich gehört zu einem Browser und enthält Variablen und einen System-Prompt. Ein Profil hat eine oder mehrere Versionen. Jede Version enthält eigene Variablen. Ein Arbeitsbereich kann eine Profilversion geladen haben.
    ARBEITSBEREICH ||--o{ VARIABLE : "enthält"
    PROFIL ||--|{ PROFILVERSION : "hat"
    PROFILVERSION ||--o{ VARIABLE : "enthält"
    ARBEITSBEREICH }o--o| PROFILVERSION : "geladen"
```

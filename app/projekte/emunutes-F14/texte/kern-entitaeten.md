[Tabelle 1]

Wird eine Besprechung gelöscht, verschwinden auch ihr Ton, die Rohfassung, beide Iterationen und das Protokoll.

```mermaid
erDiagram
    accTitle: Datenmodell von emunutes-F14
    accDescr: Ein Browser hat Besprechungen und Kodierprofile. Eine Besprechung enthält Absätze der Rohfassung, bis zu zwei Iterationen und höchstens ein Protokoll. Eine Iteration enthält Kodierungen. Die erste Iteration enthält Themen. Ein Kodierprofil enthält Kategorien.
    BROWSER ||--o{ BESPRECHUNG : "hat"
    BROWSER ||--o{ KODIERPROFIL : "hat"
    BESPRECHUNG ||--o{ ABSATZ : "Rohfassung"
    BESPRECHUNG ||--o{ ITERATION : "enthält"
    BESPRECHUNG ||--o| PROTOKOLL : "führt zu"
    ITERATION ||--o{ KODIERUNG : "enthält"
    ITERATION ||--o{ THEMA : "bildet"
    KODIERPROFIL ||--|{ KATEGORIE : "besteht aus"
```

**Status einer Besprechung**

[Tabelle 2]

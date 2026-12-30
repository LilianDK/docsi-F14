[Tabelle 1]

```mermaid
erDiagram
    accTitle: Datenmodell von firefly-ARC
    accDescr: Zu einer Person gehören höchstens ein Profil und bis zu 49 weitere Versionen. Jede Version enthält eine deutsche und eine englische Fassung des Lebenslaufs. Ein Projekt im Lebenslauf kann auf eine Projektreferenz verweisen.
    PROFIL ||--|{ LEBENSLAUF : "de und en"
    PROFILVERSION ||--|{ LEBENSLAUF : "de und en"
    PROFIL |o--o{ PROFILVERSION : "gleiche ownerId"
    LEBENSLAUF ||--o{ PROJEKT : "enthält"
    PROJEKT }o--o| PROJEKTREFERENZ : "verknüpft"
```

Die Datenbank erzwingt die Beziehungen nicht. Wird eine Referenz gelöscht, bleibt im Profil der letzte Stand stehen.

leaper-ARC ist ein einzelner Dienst. Die Oberfläche braucht keine fremden Bibliotheken.

```mermaid
flowchart TB
    accTitle: Komponenten von leaper-ARC
    accDescr: Der Browser spricht mit der App. Die App prüft jede Sitzung beim App-Portal. Sie speichert Daten in einer SQLite-Datei und wertet Texte mit eigenen Wortvektoren aus. Optional sendet sie Aufzeichnungen an Langfuse.
    person([Person]) --> browser[Browser]
    subgraph leaper [leaper-ARC]
        app[App<br/>FastAPI]
        topics[Zuordnung der Themen<br/>Wortvektoren]
        db[(SQLite)]
        app --> topics
        app --> db
    end
    browser --> app
    app --> portal[App-Portal]
    app -. optional .-> langfuse[Langfuse]
```

[Tabelle 1]

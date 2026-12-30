hornet-ARC ist ein einzelner Dienst. Er liefert Oberfläche und API aus.

```mermaid
flowchart TB
    accTitle: Komponenten von hornet-ARC
    accDescr: Der Browser spricht mit der App. Die App speichert Referenzen in einer SQLite-Datei. Für Vorschläge fragt sie ein Sprachmodell. Optional sendet sie Aufzeichnungen an Langfuse.
    person([Person]) --> browser[Browser]
    subgraph hornet [hornet-ARC]
        app[App<br/>FastAPI]
        db[(SQLite)]
        app --> db
    end
    browser --> app
    app --> llm[Sprachmodell<br/>OpenAI-kompatibel]
    app -. optional .-> langfuse[Langfuse]
```

[Tabelle 1]

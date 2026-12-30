quackflow-F14 besteht aus zwei Diensten. Beide sind in Python mit FastAPI geschrieben.

```mermaid
flowchart TB
    accTitle: Komponenten von quackflow-F14
    accDescr: Der Browser spricht nur mit der App. Die App nutzt den Extractor für Text und Markierungen, das Sprachmodell zum Auslesen und den Datenordner für Einstellungen und Profile. Optional sendet sie Aufzeichnungen an Langfuse.
    person([Person]) --> browser[Browser]
    subgraph qf [quackflow-F14]
        app[App<br/>FastAPI]
        ext[Extractor<br/>FastAPI, pdfplumber]
        data[(Datenordner<br/>JSON und Text)]
        app --> ext
        app --> data
    end
    browser --> app
    app --> llm[Sprachmodell<br/>OpenAI-kompatibel]
    app -. optional .-> langfuse[Langfuse]
```

[Tabelle 1]

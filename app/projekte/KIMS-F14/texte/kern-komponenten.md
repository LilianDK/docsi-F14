KIMS-F14 ist ein einzelner Dienst in Python mit FastAPI. Die Oberfläche kommt ohne Framework und ohne Build-Schritt aus.

```mermaid
flowchart TB
    accTitle: Komponenten von KIMS-F14
    accDescr: Der Browser spricht nur mit der App. Die App prüft die Anmeldung beim Portal und speichert in zwei Datenbanken, eine für die Einträge und eine für das Änderungsprotokoll. Optional nutzt sie ein Sprachmodell und lädt öffentliche Listen.
    person([Person]) --> browser[Browser]
    subgraph ki [KIMS-F14]
        app[App<br/>FastAPI]
        data[(kims.db<br/>Einträge und Dateien)]
        log[(kims-log.db<br/>Änderungsprotokoll)]
        app --> data
        app --> log
    end
    browser --> app
    app --> portal[Portal<br/>Anmeldung]
    app -. optional .-> llm[Sprachmodell<br/>OpenAI-kompatibel]
    app -. optional .-> lists[Öffentliche Listen]
```

[Tabelle 1]

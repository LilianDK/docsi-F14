Oberfläche und API stammen aus demselben Image und teilen sich die Projektordner. Nur die API ändert Daten. Die Oberfläche liest sie direkt aus den Dateien.

```mermaid
flowchart TB
    accTitle: Komponenten von bloodhound
    accDescr: Der Browser spricht mit der Oberfläche und öffnet Originale über die API. Die Oberfläche liest den Datenordner und schickt Änderungen an die API. Die API schreibt in den Datenordner, ruft das Sprachmodell auf und nutzt optional einen Extraktor, docsi und Langfuse.
    person([Person]) --> browser[Browser]
    subgraph bh [bloodhound]
        ui[UI<br/>Streamlit]
        api[API<br/>FastAPI]
        daten[(Projektordner<br/>input, data, output)]
        ui -- Änderungen --> api
        ui -- liest --> daten
        api -- schreibt --> daten
    end
    browser --> ui
    browser -- Originale --> api
    api --> llm[Lokales Sprachmodell]
    api -. optional .-> ext[Eigener Extraktor]
    api -. optional .-> docsi[docsi]
    api -. optional .-> langfuse[Langfuse]
```

[Tabelle 1]

**Schritte der Auswertung**

Die ersten sechs Schritte laufen je Dokument, die letzten beiden einmal je Durchgang über alle gespeicherten Ergebnisse.

[Tabelle 2]

Wird ein Dokument während der Auswertung gelöscht oder ersetzt, verwirft die API das Ergebnis.

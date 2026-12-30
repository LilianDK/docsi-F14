probe-ARC besteht aus drei Diensten: App, Extractor und Reranker. Das Sprachmodell läuft auf einem eigenen Server.

```mermaid
flowchart TB
    accTitle: Komponenten von probe-ARC
    accDescr: Der Browser spricht nur mit der App. Die App speichert Dateien im Datenordner, lässt Text vom Extractor auslesen und Treffer vom Reranker sortieren. Sprachmodell und Embedding-Modell laufen auf dem KI-Server. Auf Klick legt die App einen Eintrag in spotter-ARC an. Optional gehen Messwerte an Langfuse.
    person([Person]) --> browser[Browser]
    subgraph probe [probe-ARC]
        app[App<br/>FastAPI]
        ext[Extractor<br/>FastAPI]
        rer[Reranker<br/>llama.cpp]
        daten[(Datenordner)]
        app --> ext
        app --> rer
        app --> daten
    end
    browser --> app
    app --> ki[KI-Server<br/>Sprachmodell und Embeddings]
    app -- nach OK --> spotter[spotter-ARC]
    app -. optional .-> langfuse[Langfuse]
```

[Tabelle 1]

Die Oberfläche besteht aus HTML, CSS und JavaScript ohne Build-Schritt. Farben, Schrift und Abstände stehen in `app/static/css/theme.css`.

**Ablauf einer Auswertung**

Der Browser steuert die Auswertung. Er ruft jeden Schritt einzeln auf und zeigt so den Fortschritt. Wird die Hauptseite neu geladen oder geschlossen, bricht die Auswertung ab.

[Tabelle 2]

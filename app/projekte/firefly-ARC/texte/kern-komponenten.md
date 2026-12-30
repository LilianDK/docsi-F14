firefly-ARC besteht aus Containern. Der Browser spricht nur mit der Oberfläche, und diese leitet `/api` an den Profil-Service weiter.

```mermaid
flowchart TB
    accTitle: Komponenten von firefly-ARC
    accDescr: Der Browser spricht mit der Oberfläche auf nginx. Diese leitet Anfragen an den Profil-Service weiter. Der Profil-Service nutzt den Text-Extraktor, MongoDB und ein Sprachmodell. Er fragt das App-Portal nach der Anmeldung. Optional übernimmt er Referenzen aus dem früheren hornet und sendet Aufzeichnungen an Langfuse.
    person([Person]) --> browser[Browser]
    subgraph ff [firefly-ARC]
        ui[Oberfläche<br/>nginx]
        ps[Profil-Service<br/>FastAPI]
        ext[Text-Extraktor<br/>FastAPI]
        db[(MongoDB)]
        ui -- /api --> ps
        ps --> ext
        ps --> db
    end
    browser --> ui
    ps --> llm[Sprachmodell<br/>Ollama oder kompatibel]
    ps --> portal[App-Portal]
    ps -. einmalig .-> hornet[Früheres hornet]
    ps -. optional .-> langfuse[Langfuse]
```

[Tabelle 1]

[Tabelle 2]

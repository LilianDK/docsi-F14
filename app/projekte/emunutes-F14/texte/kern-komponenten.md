Die App besteht aus zwei Diensten: der Haupt-API mit der Oberfläche und dem Audio-Dienst. Whisper und das LLM laufen auf eigenen Servern.

```mermaid
flowchart TB
    accTitle: Komponenten von emunutes-F14
    accDescr: Der Browser nimmt auf und spricht mit der Haupt-API. Die Haupt-API speichert Dateien im Datenordner, lässt hochgeladene Dateien vom Audio-Dienst teilen und fragt Whisper und das LLM. Optional gehen Messwerte an Langfuse.
    person([Person]) --> browser[Browser<br/>Aufnahme und Anzeige]
    subgraph emunutes [emunutes-F14]
        app[Haupt-API<br/>FastAPI]
        audio[Audio-Dienst<br/>FastAPI und ffmpeg]
        daten[(Datenordner)]
        app --> audio
        app --> daten
    end
    subgraph ki [KI-Server]
        whisper[Whisper]
        llm[LLM]
    end
    browser --> app
    app --> whisper
    app --> llm
    app -. Messwerte .-> langfuse[Langfuse]
```

[Tabelle 1]

Die Oberfläche besteht aus HTML, CSS und JavaScript ohne Build-Schritt. Farben, Schriften und Abstände stehen in `app/static/css/theme.css`.

**Ablauf im Hintergrund**

Je Besprechung gibt es einen Arbeiter für Whisper und einen für die erste Iteration. Beide holen nach, was noch fehlt. Deshalb läuft eine angefangene Verarbeitung nach einem Neustart weiter.

Audio-Dienst, Whisper und LLM bekommen jeweils nur eine Anfrage zur Zeit. Gesperrt wird je Anfrage, nicht je Besprechung. So kommt ein Mitschnitt auch voran, während eine lange Datei verarbeitet wird.

[Tabelle 2]

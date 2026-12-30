emunutes-F14 schreibt Gespräche mit, kodiert sie mit der qualitativen Inhaltsanalyse nach Mayring und erstellt daraus ein Protokoll. Whisper wandelt den Ton in Text um. Ein Sprachmodell (LLM) übernimmt Kodierung und Protokoll.

Beschrieben ist Version 0.3.1. Die App bezeichnet sich selbst als Prototyp: Funktionen und gespeicherte Daten können sich noch ändern.

**Zum System gehören**

- die Oberfläche im Browser mit Aufnahme, Mitschnitt und Protokoll
- die Haupt-API mit Ablauf, Ablage und Export
- der Audio-Dienst, der hochgeladene Dateien umwandelt und teilt

**Nicht zum System gehören**

- der Whisper-Server und der LLM-Server, beide sind austauschbar
- Langfuse für die Aufzeichnung der KI-Aufrufe, das ist optional

**Grenzen**

- Die App erkennt nicht, wer spricht. Zuständige stehen nur im Protokoll, wenn der Name fällt.
- Whisper kann bei Stille oder Lärm Sätze erfinden. Bekannte Fälle filtert die App, alle erkennt sie nicht.
- Aufgenommen wird das Mikrofon des Geräts, nicht der Ton einer Videokonferenz.
- Die Kodierung ersetzt keine wissenschaftliche Auswertung. Es fehlen eine zweite kodierende Person und ein Maß für die Übereinstimmung.

Vom Gespräch zum Protokoll:

```mermaid
flowchart LR
    accTitle: Vom Gespräch zum Protokoll
    accDescr: Eine Aufnahme oder Datei wird von Whisper in die Rohfassung umgewandelt. Daraus bildet die erste Iteration Themen. Die zweite Iteration kodiert nach dem Kodierprofil. Danach folgen die Zusammenfassung je Kategorie und das Protokoll, das sich als HTML oder JSON exportieren lässt.
    a([Aufnahme<br/>oder Datei]) --> w[Rohfassung<br/>Whisper]
    w --> i1[Erste Iteration<br/>Themen]
    i1 --> i2[Zweite Iteration<br/>Kodierprofil]
    i2 --> k[Zusammenfassung<br/>je Kategorie]
    k --> p[Protokoll]
    p --> e([Export<br/>HTML, JSON])
```

[Tabelle 1]

Ton und Text gehen nur an die eingetragenen Server. Ob diese im eigenen Netz stehen, bestimmt, wer die Adressen einträgt.

So läuft eine Aufnahme durch die Schnittstellen:

```mermaid
sequenceDiagram
    accTitle: Ablauf einer Aufnahme
    accDescr: Der Browser legt eine Aufnahme an und schickt laufend Abschnitte. Die App lässt sie von Whisper umwandeln und bildet mit dem LLM Themen. Der Browser fragt den Mitschnitt regelmäßig ab. Nach dem Ende erstellt die App mit dem LLM die zweite Iteration und das Protokoll.
    participant B as Browser
    participant A as Haupt-API
    participant W as Whisper
    participant L as LLM
    B->>A: Aufnahme beginnen
    loop alle 8 bis 28 Sekunden
        B->>A: Abschnitt als WAV
        A->>W: Abschnitt umwandeln
        W-->>A: Text mit Zeitmarken
        A->>L: Themen fortschreiben
        L-->>A: Kodierungen und Themen
        B->>A: Mitschnitt abfragen
        A-->>B: Neue Absätze und Themen
    end
    B->>A: Meeting beenden
    A->>L: Zweite Iteration und Protokoll
    L-->>A: Protokoll mit Belegen
    B->>A: Besprechung laden
    A-->>B: Protokoll und Rohfassung
```

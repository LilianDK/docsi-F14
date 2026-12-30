[Tabelle 1]

Die Texte der Protokolle gehen an die Adresse in `LLM_URL`. Liegt der Server nicht im eigenen Netz, verlassen die Texte das eigene Netz.

So läuft ein neues Protokoll durch:

```mermaid
sequenceDiagram
    accTitle: Ein neues Protokoll auswerten
    accDescr: Die Oberfläche schickt das Protokoll an die API. Die API legt es ab und stellt dem Sprachmodell mehrere Fragen nacheinander. Danach vergleicht sie alle Ergebnisse und antwortet der Oberfläche, die das Ergebnis aus den Dateien liest und zeigt.
    participant U as UI
    participant A as API
    participant L as Sprachmodell
    U->>A: POST /documents
    A->>A: Original ablegen, Text auslesen
    A->>L: Themen, Protokoll ja oder nein
    L-->>A: Antwort als JSON
    A->>L: Ergebnisse und Zusammenfassung
    L-->>A: Antwort als JSON
    A->>L: Alle Ergebnisse vergleichen
    L-->>A: Widersprüche, Wiederholungen, Beziehungen
    A-->>U: Verarbeitet, Zahl der Befunde
    U->>U: Ergebnis aus den Dateien zeigen
```

**Eigener Extraktor**

Ein anderer Dienst kann den eingebauten ersetzen. Er nimmt `POST` mit der Datei im Feld `file` an. Er antwortet mit JSON und dem Feld `text`, `title` ist freiwillig. Nach 120 Sekunden bricht die Anfrage ab. Hochladen lassen sich auch dann nur HTML-Dateien, denn die App prüft die Endung vorher.

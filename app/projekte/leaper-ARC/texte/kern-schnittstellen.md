[Tabelle 1]

> [!hinweis]
> Portal und leaper-ARC müssen unter demselben Hostnamen laufen. Sonst schickt der Browser das Cookie nicht mit.

So prüft die App eine Anfrage:

```mermaid
sequenceDiagram
    accTitle: Anmeldung prüfen
    accDescr: Der Browser schickt das Cookie des Portals mit. Die App reicht es an das Portal weiter und bekommt Name und Rolle. Danach prüft sie das Recht, speichert und antwortet. Ist das Portal nicht erreichbar, lehnt sie die Anfrage ab.
    participant B as Browser
    participant L as leaper-ARC
    participant P as App-Portal
    participant D as SQLite
    B->>L: Anfrage mit Cookie
    L->>P: Sitzung prüfen
    P-->>L: Name und Rolle
    L->>L: Recht prüfen
    L->>D: Lesen oder schreiben
    L-->>B: Antwort
```

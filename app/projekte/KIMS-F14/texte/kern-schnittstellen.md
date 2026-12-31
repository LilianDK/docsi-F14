[Tabelle 1]

> [!hinweis]
> KIMS lädt immer ganze Listen und gleicht sie selbst ab. Welche Pakete Sie einsetzen, erfahren die Anbieter der Listen nicht.

So entsteht ein Entwurf der KI:

```mermaid
sequenceDiagram
    accTitle: Begründung von der KI entwerfen lassen
    accDescr: Der Browser fordert für ein Merkmal einen Entwurf an. Die App schickt die drei Zweckfelder und den Prompt an das Sprachmodell. Sie speichert den Entwurf mit der Kennzeichnung KI-generiert. Die Person bestätigt oder ändert ihn, dann steht dort Human Control.
    participant B as Browser
    participant A as App
    participant L as Sprachmodell
    B->>A: Entwurf anfordern
    A->>L: Zweckfelder und Prompt
    L-->>A: Ergebnis und Begründung
    A-->>B: Entwurf, KI-generiert
    B->>A: Bestätigen oder ändern
    A-->>B: Human Control
```

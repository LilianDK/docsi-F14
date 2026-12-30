[Tabelle 1]

Die Texte der Unterlagen gehen an die eingetragene Adresse des Sprachmodells. Steht sie im Internet, verlassen die Texte das eigene Netz.

So beantwortet der Chat eine Frage:

```mermaid
sequenceDiagram
    accTitle: Ablauf einer Frage im Chat
    accDescr: Der Browser schickt die Frage an die App. Die App lässt das Sprachmodell Suchbegriffe und passende Teile nennen. Danach sucht sie mit Embeddings und Wörtern, und der Reranker sortiert die Treffer. Der Browser schickt die gefundenen Absätze zur Antwort, das Sprachmodell formuliert sie mit Quellen.
    participant B as Browser
    participant A as App
    participant K as KI-Server
    participant R as Reranker
    B->>A: Textstellen suchen
    A->>K: Suchbegriffe und Teile erkennen
    K-->>A: Begriffe und Teile
    A->>K: Embedding der Frage
    K-->>A: Vektor
    A->>R: Treffer sortieren
    R-->>A: Reihenfolge
    A-->>B: Gefundene Absätze
    B->>A: Antwort anfordern
    A->>K: Frage mit Absätzen
    K-->>A: Aussagen mit Quellen
    A-->>B: Antwort
```

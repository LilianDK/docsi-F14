[Tabelle 1]

> [!hinweis]
> Lebensläufe enthalten Personaldaten. Beim Import, beim Übersetzen und bei Korrekturen gehen Texte an das Sprachmodell. Liegt es nicht im eigenen Netz, verlassen die Daten das eigene Netz.

So läuft ein Import ab:

```mermaid
sequenceDiagram
    accTitle: Lebenslauf importieren
    accDescr: Der Browser lädt die Datei hoch. Der Profil-Service lässt den Text auslesen und fragt das Sprachmodell zweimal, für Deutsch und für Englisch. Er antwortet mit einem Entwurf. Erst wenn die Person speichert, landet das Profil in der Datenbank.
    participant B as Browser
    participant P as Profil-Service
    participant E as Text-Extraktor
    participant L as Sprachmodell
    participant D as MongoDB
    B->>P: Datei zum Import
    P->>E: Datei
    E-->>P: Text
    P->>L: Text, deutsche Fassung
    L-->>P: JSON
    P->>L: Text, englische Fassung
    L-->>P: JSON
    P-->>B: Entwurf, nichts gespeichert
    B->>P: Profil nach „Speichern“
    P->>D: Profil ablegen
```

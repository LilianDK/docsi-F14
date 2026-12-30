firefly-ARC verwaltet Mitarbeiterprofile im Europass-Format und gemeinsame Projektreferenzen. Das Formular füllt einen Lebenslauf, der sofort neben ihm erscheint. Ein lokales Sprachmodell (LLM) liest bisherige Lebensläufe aus, übersetzt Profile und schlägt Korrekturen vor.

Die Oberfläche trägt Version 0.2.1, der Profil-Service Version 0.7.0.

**Zum System gehören**

- die Oberfläche mit den Fenstern „Mein Profil“ und „Projektreferenzen“
- der Profil-Service, das gemeinsame Backend
- der Text-Extraktor für PDF und Word
- MongoDB als Datenbank
- ein mitgeliefertes Ollama mit Sprachmodell, austauschbar

**Nicht zum System gehören**

- das App-Portal, es übernimmt die Anmeldung
- das frühere hornet, aus dem Referenzen einmalig übernommen werden
- Langfuse, es ist optional

**Grenzen**

- Gescannte PDFs ohne Texterkennung und alte Word-Dateien (.doc) lassen sich nicht einlesen.
- Das Fenster „Projektreferenzen“ gibt es nur auf Deutsch.
- Die App nennt sich selbst einen Prototyp.

Vom Lebenslauf zum Profil:

```mermaid
flowchart LR
    accTitle: Vom bisherigen Lebenslauf zum Profil
    accDescr: Eine Person lädt einen Lebenslauf hoch. Der Text-Extraktor liest den Text. Das Sprachmodell ordnet ihn den Feldern zu, einmal für Deutsch und einmal für Englisch. Das Ergebnis erscheint im Formular. Erst nach der Prüfung wird gespeichert.
    a([PDF oder Word<br/>hochladen]) --> b[Text auslesen]
    b --> c[Felder zuordnen<br/>Deutsch, dann Englisch]
    c --> d[Formular zeigt<br/>den Entwurf]
    d --> e{Von der Person<br/>geprüft?}
    e -- ja --> f([Speichern])
    e -- nein --> d
```

hornet-ARC sammelt Projektreferenzen an einer Stelle. Referenzen lassen sich erfassen, suchen und als Word-Steckbrief weitergeben. Ein lokales Sprachmodell (LLM) hilft beim Ausfüllen und Korrigieren.

Beschrieben ist die Version 1.0.0.

> [!hinweis]
> Dieselben Funktionen gibt es inzwischen auch in firefly-ARC, im Fenster „Projektreferenzen“. Prüfen Sie vor einer neuen Installation, welche App Sie nutzen wollen.

**Zum System gehören**

- eine Python-App mit Oberfläche und API
- eine SQLite-Datei mit allen Referenzen

**Nicht zum System gehören**

- der Server mit dem Sprachmodell
- SharePoint, dort liegen die Projektunterlagen
- Langfuse, es ist optional

**Grenzen**

- Die Suche findet Wörter, keine Bedeutungen.
- Eingescannte PDFs ohne Texterkennung lassen sich nicht auslesen.
- Die App nennt sich selbst einen Prototyp.

Der Weg vom Dokument zur Referenz:

```mermaid
flowchart LR
    accTitle: Vom Dokument zur Referenz
    accDescr: Eine Person lädt ein Dokument hoch. Ist das Sprachmodell erreichbar, füllt es das Formular vor. Sonst füllt die Person es von Hand aus. Sie prüft die Angaben und speichert.
    a([PDF oder Word<br/>hochladen]) --> b{Sprachmodell<br/>erreichbar?}
    b -- ja --> c[Felder werden<br/>vorausgefüllt]
    b -- nein --> d[Von Hand<br/>ausfüllen]
    c --> e[Person prüft]
    d --> e
    e --> f([Speichern])
```

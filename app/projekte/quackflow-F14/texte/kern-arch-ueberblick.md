quackflow-F14 liest Werte aus PDF-Dokumenten und stellt sie als Tabelle dar. Welche Werte gesucht werden, legen die Nutzenden als Variablen fest. Ein Sprachmodell (LLM) im eigenen Netz oder einfache Suchmuster lesen die Werte aus. Das Ergebnis lässt sich als Excel-Datei ausgeben.

Beschrieben ist die Version 1.16.2.

**Zum System gehören**

- die App mit Oberfläche und API
- der Extractor, er liest Text aus PDFs und markiert Fundstellen
- der Datenordner mit Einstellungen und Profilen

**Nicht zum System gehören**

- der Server mit dem Sprachmodell
- Langfuse, es ist optional

**Grenzen**

- Eingescannte PDFs ohne Textebene lassen sich nicht auslesen.
- Hochgeladene Dokumente und Ergebnisse speichert die App nicht.
- Die App nennt sich selbst einen Prototyp.

Der Weg vom PDF zur Tabelle:

```mermaid
flowchart LR
    accTitle: Vom PDF zur Excel-Datei
    accDescr: Der Extractor liest den Text aus dem PDF. Ist die KI erreichbar, liest sie die Werte aus. Sonst suchen Muster nach den Werten. Danach markiert der Extractor die Fundstellen. Die Person prüft das Ergebnis und gibt es als Excel-Datei aus.
    a([PDF oder ZIP<br/>hochladen]) --> b[Text auslesen]
    b --> c{KI erreichbar?}
    c -- ja --> d[KI liest<br/>die Werte]
    c -- nein --> e[Suchmuster finden<br/>die Werte]
    d --> f[Fundstellen<br/>markieren]
    e --> f
    f --> g([Prüfen und als<br/>Excel ausgeben])
```

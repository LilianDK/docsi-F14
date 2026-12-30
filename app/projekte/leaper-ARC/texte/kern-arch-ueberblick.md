leaper-ARC ist die gemeinsame Kartei der Geschäftspartner. Alle Angemeldeten pflegen Angaben, Konzernverbindungen, Verträge und Notizen in einer Tabelle. Graph und Radar zeigen Beziehungen und Kompetenzen.

Beschrieben ist die Version 1.11.1.

**Zum System gehören**

- eine Python-App mit Oberfläche und API
- eine SQLite-Datei im Datenordner
- mitgelieferte Wortvektoren für den Radar

**Nicht zum System gehören**

- das App-Portal, es prüft Anmeldung und Rolle
- die Ablage, in der die Verträge liegen
- Langfuse, es ist optional

**Grenzen**

- Ohne App-Portal kommt niemand hinein.
- Die App speichert nur Links und Pfade zu Verträgen, keine Dateien.
- Sie verschickt keine Benachrichtigungen.
- Der Radar ordnet Sätze auch falsch zu. Alle können ihn korrigieren.

So entsteht der Radar:

```mermaid
flowchart LR
    accTitle: Von Texten zum Radar
    accDescr: Die App zerlegt Beschreibungen und Notizen in Sätze. Sie vergleicht jeden Satz mit den Stichwörtern der Themen. Passt ein Thema, erscheint der Partner dort als Punkt. Sonst bleibt der Satz draußen. Personen können die Zuordnung korrigieren.
    a([Beschreibung<br/>und Notizen]) --> b[In Sätze<br/>zerlegen]
    b --> c{Passt ein<br/>Thema?}
    c -- ja --> d[Punkt im Radar]
    c -- nein --> e([Bleibt draußen])
    d --> f([Person prüft<br/>und korrigiert])
```

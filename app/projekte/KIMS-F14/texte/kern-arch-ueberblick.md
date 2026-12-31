KIMS-F14 ist Inventar und Dokumentation aller KI-Anwendungen einer Organisation. Zu jeder Anwendung gibt es ein Factsheet mit Zweck, Einstufung nach KI-Verordnung, Risiken, Maßnahmen, Datensätzen und Softwarebestandteilen. Ein Report fasst alles zusammen.

Beschrieben ist die Version 0.25.0.

**Zum System gehören**

- die App mit Oberfläche und API
- die Datenbank mit allen Einträgen und Dateien
- die Log-Datenbank mit dem Änderungsprotokoll

**Nicht zum System gehören**

- das Portal für die Anmeldung
- der Server mit dem Sprachmodell, er ist optional
- die öffentlichen Listen zu Sicherheitslücken und Vorgaben

**Grenzen**

- Risikostufen sind eine Orientierung und keine Rechtsberatung.
- KIMS speichert Angaben über Daten und ihren Ablageort, nicht die Daten selbst.
- Die mitgelieferten Einträge sind Vorschläge, die noch niemand geprüft hat.
- Die App nennt sich selbst einen Prototyp.

Der Weg von einer neuen Anwendung zum Report:

```mermaid
flowchart LR
    accTitle: Von der neuen KI-Anwendung zum Report
    accDescr: Zuerst wird die Anwendung mit ihrem Zweck erfasst. Dann wird geprüft, ob sie ein KI-System ist. Ist sie eines, folgt die Risikostufe. Danach werden Risiken und Maßnahmen eingetragen. Eine Person prüft das Factsheet. Der Report zeigt den Stand.
    a([Anwendung<br/>erfassen]) --> b{KI-System?}
    b -- ja --> c[Risikostufe<br/>festlegen]
    b -- nein --> d[Begründung<br/>festhalten]
    c --> e[Risiken und<br/>Maßnahmen]
    d --> f[Factsheet<br/>prüfen]
    e --> f
    f --> g([Management-Report])
```

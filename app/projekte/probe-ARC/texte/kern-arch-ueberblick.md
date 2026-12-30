probe-ARC liest Ausschreibungsunterlagen und stuft sie als RFI (Informationsanfrage) oder RFP (Angebotsaufforderung) ein. Danach zerlegt die App sie in Teile, die RFx-Anatomie. Zu jedem Teil entstehen Zusammenfassung, Deutung und Bieterfragen. Die Arbeit übernimmt ein Sprachmodell (LLM).

Beschrieben ist Version 0.15.0.

**Zum System gehören**

- die Oberfläche im Browser mit Hauptseite und Opportunity File
- die App mit allen Schnittstellen, Prüfungen und der Ablage
- der Extractor, der Text aus den Unterlagen liest
- der Reranker, der im Chat die Treffer sortiert

**Nicht zum System gehören**

- der Server mit Sprachmodell und Embedding-Modell
- spotter-ARC, dort kann probe-ARC einen Eintrag anlegen
- Langfuse für die Aufzeichnung der KI-Aufrufe, das ist optional

**Grenzen**

- Eingescannte PDFs ohne Textebene liest die App nicht. Eine Texterkennung fehlt.
- Alte Office-Formate wie .doc und .xls werden nicht unterstützt.
- Die App prüft, ob ein Zitat im Original steht. Ob die KI die Stelle richtig deutet, prüft sie nicht.
- Der Chat sieht nur gefundene Textstellen. Fragen nach einer vollständigen Liste beantwortet er womöglich lückenhaft.
- Die kritische Prüfung ersetzt keine Rechtsberatung.

Von den Unterlagen zum Opportunity File:

```mermaid
flowchart LR
    accTitle: Von den Unterlagen zum Opportunity File
    accDescr: Aus den Unterlagen liest die App den Text. Sie stuft die Ausschreibung ein und ordnet die Absätze den Teilen der RFx-Anatomie zu. Je Teil entstehen Auswertung, Prüfung und Bieterfragen. Danach folgen Überblick und Management-Bericht. Alles wird als Opportunity File abgelegt.
    a([Unterlagen]) --> b[Text auslesen]
    b --> c[Einstufen<br/>RFI oder RFP]
    c --> d[Absätze zuordnen<br/>RFx-Anatomie]
    d --> e[Je Teil auswerten<br/>und prüfen]
    e --> f[Überblick und<br/>Management-Bericht]
    f --> g([Opportunity File])
```

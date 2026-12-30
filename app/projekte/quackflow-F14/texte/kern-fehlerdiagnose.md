1. Lesen Sie die Statuszeile der App.
2. Öffnen Sie `GET /api/health`. Dort stehen Extractor, Modell und verfügbare Modelle.
3. Werten Sie das Dokument mit „Keine KI“ aus. Klappt das, liegt der Fehler beim Sprachmodell.
4. Lesen Sie das [Protokoll](#kern-logging) des betroffenen Dienstes.
5. Notieren Sie Version, Uhrzeit und Text der Meldung.

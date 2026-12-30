1. Lesen Sie die Statuszeile über dem Formular.
2. Öffnen Sie `GET /api/health`. Ein Fehler deutet auf die Datenbank.
3. Öffnen Sie `GET /api/status`. Das Feld `message` nennt den Fehler des Sprachmodells.
4. Lesen Sie das [Protokoll](#kern-logging) des Profil-Service.
5. Notieren Sie Version, Uhrzeit und Text der Meldung.

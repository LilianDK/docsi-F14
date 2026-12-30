1. Öffnen Sie `GET /health` der API. Kommt keine Antwort, läuft die API nicht.
2. Öffnen Sie `GET /llm`. Das Feld `error` nennt den genauen Fehler.
3. Lesen Sie die letzten Zeilen im [Protokoll der Dienste](#kern-logging).
4. Öffnen Sie die Antwort des Modells in `output/confluence/`.
5. Notieren Sie Version, Uhrzeit und den Text der Meldung.

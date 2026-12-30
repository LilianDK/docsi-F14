Gesichert wird die Datenbankdatei.

**Mit Docker Compose sichern**

1. Halten Sie die App an. So ist die Kopie vollständig.
2. Kopieren Sie die Datei aus dem Volume.
3. Starten Sie die App wieder.

```bash
docker compose stop
docker compose cp hornet-arc:/data/referenzen.db ./referenzen-$(date +%F).db
docker compose start
```

**Zurückspielen**

1. Sichern Sie zuerst den aktuellen Stand.
2. Halten Sie die App an.
3. Kopieren Sie die Sicherung an ihren Platz.
4. Starten Sie die App.
5. Vergleichen Sie die Zahl der Referenzen.

Ohne Docker kopieren Sie bei angehaltener App die Datei `data/referenzen.db`.

> [!achtung]
> `docker compose down -v` löscht auch die Datenbank.

Der JSON-Export eignet sich als zweite Sicherung. Beim Import vergibt die App neue Nummern.

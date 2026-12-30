Gesichert wird die Datenbank. Eine eigene Sicherung bringt die App nicht mit.

**Sichern**

1. Schreiben Sie die Datenbank in eine Datei.
2. Legen Sie die Datei an einem geschützten Ort ab. Sie enthält Personaldaten.

```bash
docker compose exec -T mongo mongodump --db firefly_arc --archive --gzip > firefly-$(date +%F).gz
```

**Zurückspielen**

1. Sichern Sie zuerst den aktuellen Stand.
2. Spielen Sie die Datei zurück. Der Befehl ersetzt vorhandene Sammlungen.
3. Starten Sie den Profil-Service neu.
4. Prüfen Sie ein Profil und eine Referenz.

```bash
docker compose exec -T mongo mongorestore --archive --gzip --drop < firefly-2026-12-25.gz
```

> [!achtung]
> `docker compose down -v` löscht die Datenbank und das geladene Modell.

Referenzen lassen sich zusätzlich mit `GET /api/export.json` sichern. Beim Import bekommen sie neue Nummern.

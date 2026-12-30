Gesichert wird der Datenordner. Darin stehen Besprechungen und Kodierprofile. Eine eigene Sicherung bringt die App nicht mit.

**Sichern**

1. Warten Sie, bis keine Aufnahme mehr läuft.
2. Halten Sie die App an.
3. Kopieren Sie den Datenordner an einen anderen Ort.
4. Starten Sie die App wieder.

```bash
docker compose stop app
cp -r data "data-$(date +%F)"
docker compose start app
```

**Zurückspielen**

1. Halten Sie die App an.
2. Benennen Sie den aktuellen Datenordner um.
3. Kopieren Sie die Sicherung an seine Stelle.
4. Starten Sie die App.
5. Öffnen Sie zur Kontrolle eine Besprechung.

**Im Cluster**

Die Daten liegen auf einem Volume. Der Chart kennzeichnet es so, dass es beim Löschen der App erhalten bleiben soll. Eine Sicherung ersetzt das nicht, sie muss die Plattform übernehmen.

> [!achtung]
> Sicherungen enthalten Gesprächsinhalte. Was in der App gelöscht wurde, steht in älteren Sicherungen weiter.

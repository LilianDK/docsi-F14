Gesichert werden `data/`, `input/` und `output/`. Haben Sie Prompts oder Definitionen geändert, sichern Sie auch `prompt/` und `definitions/`. Eine eigene Sicherung bringt die App nicht mit.

**Sichern**

1. Warten Sie, bis keine Auswertung mehr läuft.
2. Halten Sie die Dienste an.
3. Kopieren Sie die Ordner an einen anderen Ort.
4. Starten Sie die Dienste wieder.

```bash
docker compose stop api ui
tar czf "bloodhound-$(date +%F).tgz" data input output prompt definitions
docker compose start api ui
```

**Zurückspielen**

1. Halten Sie die Dienste an.
2. Benennen Sie die aktuellen Ordner um.
3. Entpacken Sie die Sicherung.
4. Starten Sie die Dienste.
5. Öffnen Sie zur Kontrolle „Timeline“.

**Im Cluster**

> [!achtung]
> Deinstallieren löscht den vom Chart angelegten Datenspeicher und womöglich auch die Daten. Sichern Sie vorher. Mit `persistence.existingClaim` nutzen Sie einen Datenspeicher, der unabhängig bleibt.

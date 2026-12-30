Gesichert wird der Datenordner. Darin stehen Opportunity Files, Berichte, Legal-Einwände und alle Vorgaben. Eine eigene Sicherung bringt die App nicht mit.

**Sichern**

1. Warten Sie, bis keine Auswertung mehr läuft.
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
5. Öffnen Sie zur Kontrolle ein Opportunity File.

**Im Cluster**

Der Chart kennzeichnet den Datenspeicher so, dass er beim Löschen der App erhalten bleibt. Eine Sicherung ersetzt das nicht.

> [!achtung]
> Sicherungen enthalten Texte aus Ausschreibungen.

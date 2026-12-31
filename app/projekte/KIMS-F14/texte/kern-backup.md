Gesichert wird der Datenordner. Er enthält `kims.db` und `kims-log.db`. Beide gehören zusammen.

**Sichern**

1. Halten Sie die App an.
2. Packen Sie den Ordner `data`.
3. Starten Sie die App wieder.

```bash
docker compose stop app
tar czf kims-$(date +%F).tar.gz data
docker compose start app
```

**Zurückspielen**

1. Halten Sie die App an.
2. Benennen Sie den vorhandenen Ordner `data` um.
3. Entpacken Sie die Sicherung.
4. Starten Sie die App.
5. Prüfen Sie in der Verwaltung das Änderungsprotokoll.

Ist `LOG_DIR` gesetzt, sichern Sie auch diesen Ordner. Im Cluster liegt der Datenordner auf einem Volume. Eine Sicherung richtet der Chart nicht ein.

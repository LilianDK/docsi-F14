Gesichert wird der Datenordner. Er enthält alle Profile, Variablen und Prompts.

**Sichern**

1. Halten Sie die App an.
2. Packen Sie den Ordner `data`.
3. Starten Sie die App wieder.

```bash
docker compose stop app
tar czf quackflow-$(date +%F).tar.gz data
docker compose start app
```

**Zurückspielen**

1. Halten Sie die App an.
2. Benennen Sie den vorhandenen Ordner `data` um.
3. Entpacken Sie die Sicherung.
4. Starten Sie die App.
5. Prüfen Sie, ob alle Profile da sind.

Im Cluster liegt der Ordner auf einem Volume. Es bleibt erhalten, wenn die App gelöscht wird. Eine Sicherung richtet der Chart nicht ein.

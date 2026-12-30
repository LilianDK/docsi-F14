Gesichert wird der Datenordner. Er enthält die Datenbank `leaper.db` und den Ordner `documents`.

**Sichern**

1. Halten Sie die App an. So ist die Kopie vollständig.
2. Packen Sie den Ordner `data`.
3. Starten Sie die App wieder.
4. Legen Sie die Datei an einem geschützten Ort ab. Sie enthält Personaldaten.

```bash
docker compose stop app
tar czf leaper-$(date +%F).tar.gz data
docker compose start app
```

**Zurückspielen**

1. Halten Sie die App an.
2. Benennen Sie den vorhandenen Ordner `data` um.
3. Entpacken Sie die Sicherung.
4. Starten Sie die App.
5. Vergleichen Sie die Zahl der Geschäftspartner.

Im Cluster liegt der Ordner auf einem Volume. Es bleibt erhalten, wenn die App gelöscht wird. Eine Sicherung richtet der Chart nicht ein.

> [!hinweis]
> Der Excel-Export ersetzt keine Sicherung. Einen Import gibt es nicht.

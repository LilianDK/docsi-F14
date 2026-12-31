**Mit Docker Compose**

1. Erstellen Sie eine [Sicherung](#kern-backup).
2. Holen Sie den neuen Stand.
3. Bauen und starten Sie die App.
4. Prüfen Sie die Versionsnummer neben dem Namen und die Zahl der Anwendungen.

```bash
git pull
docker compose up -d --build
```

**Unter Windows ohne Docker**

1. Schließen Sie das schwarze Fenster.
2. Sichern Sie den Ordner `data`.
3. Holen Sie den neuen Stand mit `git pull`.
4. Starten Sie `start-windows.bat`.

**Im Cluster**

Ein Push auf `main` baut das Image und trägt den neuen Tag in die Helm-Werte ein, sobald das Veröffentlichen eingeschaltet ist. Argo CD übernimmt ihn.

Was neu ist, steht in der App beim Info-Symbol neben der Versionsnummer.

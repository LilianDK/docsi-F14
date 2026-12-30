**Mit Docker Compose**

1. Erstellen Sie eine [Sicherung](#kern-backup).
2. Holen Sie den neuen Stand.
3. Bauen und starten Sie die App.
4. Prüfen Sie Versionsnummer und Tabelle.

```bash
git pull
docker compose up -d --build
```

Beim Start stellt die App ältere Daten selbst um. Jede Umstellung läuft genau einmal. Eine ältere Version kann mit umgestellten Daten Fehler zeigen. Spielen Sie für den Rückweg deshalb auch die Sicherung zurück.

**Im Cluster**

Ein Push auf `main` testet den Code, baut das Image und trägt den Tag in die Helm-Werte ein. Argo CD übernimmt ihn.

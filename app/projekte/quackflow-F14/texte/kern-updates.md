**Mit Docker Compose**

1. Erstellen Sie eine [Sicherung](#kern-backup).
2. Holen Sie den neuen Stand.
3. Bauen und starten Sie die Dienste.
4. Prüfen Sie Statuszeile und Profile.

```bash
git pull
docker compose up -d --build
```

**Im Cluster**

Ein Push auf `main` testet den Code, baut die Images und trägt den neuen Tag in die Helm-Werte ein. Argo CD übernimmt ihn.

Zurück zur alten Version kommen Sie, indem Sie den Commit mit dem Tag in Git rückgängig machen.

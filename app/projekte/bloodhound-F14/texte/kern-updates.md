**Mit Docker Compose**

1. Erstellen Sie eine [Sicherung](#kern-backup).
2. Holen Sie den neuen Stand.
3. Bauen und starten Sie die Dienste neu.
4. Prüfen Sie `GET /health`. Dort steht die Version.

```bash
git pull
docker compose up -d --build
```

Release Notes enthält das Repository nicht.

**Neues Image veröffentlichen**

1. Erhöhen Sie die Version in `pyproject.toml` und in `src/bloodhound_f14/__init__.py`.
2. Übernehmen Sie die Änderung in `main`.
3. Starten Sie in GitHub unter „Actions“ den Workflow „Docker image“.
4. Tragen Sie die neue Version in den Helm-Werten unter `image` ein.

Der Workflow startet nicht von selbst bei einem Push. Bei einem Pull Request baut und prüft er nur.

**Zurück zur alten Version**

1. Machen Sie die Änderung in Git rückgängig.
2. Spielen Sie bei Bedarf die Sicherung zurück.

Ob eine ältere Version neuere Daten lesen kann, ist nicht dokumentiert.

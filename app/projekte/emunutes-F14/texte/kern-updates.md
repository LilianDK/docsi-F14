**Mit Docker Compose**

1. Erstellen Sie eine [Sicherung](#kern-backup).
2. Holen Sie den neuen Stand.
3. Bauen und starten Sie die App neu.
4. Laden Sie die Seite neu.
5. Prüfen Sie die Versionsnummer oben links.

```bash
git pull
docker compose up -d --build
```

Was neu ist, zeigt das Info-Symbol neben der Versionsnummer.

**Im Cluster**

Ein Push auf `main` baut neue Images, sofern sich mehr als Dokumentation oder Chart ändert. Der Workflow schreibt das neue Tag in die Helm-Werte. Argo CD übernimmt es automatisch.

**Zurück zur alten Version**

1. Stellen Sie den alten Stand des Codes wieder her. Im Cluster tragen Sie in `values-prod.yaml` unter `image.tag` das alte Tag ein.
2. Spielen Sie bei Bedarf die Sicherung von vor dem Update zurück.

Der nächste Push auf `main` überschreibt das Tag wieder. Ob eine ältere Version neuere Daten lesen kann, ist nicht dokumentiert.

**Besprechungen aus Versionen vor 0.3.0**

Sie bleiben lesbar. Themen bekommen sie, wenn Sie sie mit einem anderen Kodierprofil neu auswerten.

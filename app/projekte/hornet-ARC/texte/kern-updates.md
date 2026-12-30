**Mit Docker Compose**

1. Erstellen Sie eine [Sicherung](#kern-backup).
2. Holen Sie den neuen Stand.
3. Bauen und starten Sie die App.
4. Prüfen Sie Versionsnummer und Zahl der Referenzen.

```bash
git pull
docker compose up -d --build
```

Beim Start bringt die App ältere Datenbanken selbst auf den neuen Stand. Spielen Sie für den Rückweg auch die Sicherung zurück.

**Im Cluster**

Ein Merge auf `main` baut ein neues Image. Der Chart holt es beim nächsten Start des Pods, denn `pullPolicy` steht auf Always.

**Umstieg auf firefly-ARC**

firefly-ARC übernimmt alle Referenzen einmalig aus einem laufenden hornet-ARC. Lassen Sie die App dafür eingeschaltet, bis die Übernahme geprüft ist.

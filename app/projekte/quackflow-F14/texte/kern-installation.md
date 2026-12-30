**Voraussetzungen**

- Docker mit Compose
- ein OpenAI-kompatibler Server mit einem Sprachmodell, empfohlen
- der freie Port 8765

**Mit Docker Compose**

1. Kopieren Sie `.env.example` nach `.env`.
2. Tragen Sie Adresse und Namen des Sprachmodells ein.
3. Starten Sie die Dienste.
4. Öffnen Sie `http://localhost:8765`.

```bash
cp .env.example .env
docker compose up -d --build
```

**Im Cluster mit Argo CD**

1. Legen Sie in Argo CD eine Anwendung mit dem Pfad `charts/quackflowf14` an.
2. Tragen Sie `values-prod.yaml` als Werte-Datei ein.
3. Tragen Sie Adresse und Namen des Sprachmodells ein.
4. Richten Sie die Route der Plattform auf den Service der App.

**Prüfen, ob es geklappt hat**

1. Öffnen Sie die App.
2. Lesen Sie die Statuszeile. Dort muss „Bereit“ stehen.
3. Laden Sie ein Test-PDF hoch.
4. Vergleichen Sie die Tabelle mit dem Dokument.

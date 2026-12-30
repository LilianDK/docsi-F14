**Voraussetzungen**

- Docker mit Compose
- ein Prozessor mit amd64, wenn Sie das fertige Image nutzen
- etwa 5 GB Platz für das Standardmodell

**Mit Docker Compose**

1. Kopieren Sie `.env.example` nach `.env`.
2. Setzen Sie auf Wunsch `SEED_DEMO=0`. Dann startet die App ohne Beispieldaten.
3. Starten Sie die App.
4. Warten Sie, bis das Modell geladen ist.
5. Öffnen Sie `http://localhost:8501`.

```bash
cp .env.example .env
docker compose up --build
```

**Mit eigenem Sprachmodell**

1. Setzen Sie in der `.env` `LLM_PROVIDER`, `LLM_URL` und `LLM_MODEL`.
2. Starten Sie nur API und Oberfläche.

```bash
docker compose up --build api ui
```

**Im Cluster mit Helm und Argo CD**

1. Legen Sie die Anwendung in Argo CD an. Der Pfad ist `charts/bloodhound`, die Werte stehen in `values-prod.yaml`.
2. Setzen Sie den Parameter `llm.baseUrl` in Argo CD.
3. Setzen Sie `publicApiUrl` auf die Adresse, unter der der Browser die API erreicht.

**Prüfen, ob es geklappt hat**

1. Öffnen Sie `GET /llm` der API.
2. Prüfen Sie, dass `reachable` und `model_available` auf `true` stehen.
3. Laden Sie ein kleines Protokoll hoch.
4. Öffnen Sie die Ansicht „Timeline“.

**Ohne Docker, zum Entwickeln**

Nötig ist Python ab 3.10. Die Befehle stehen in der README unter „Development“. Die Tests brauchen kein Sprachmodell.

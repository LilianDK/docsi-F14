**Voraussetzungen**

- Docker mit Compose
- ein Whisper-Server mit `/v1/audio/transcriptions`
- ein LLM-Server mit `/v1/chat/completions`
- ein freier Port, Standard ist 8766
- HTTPS, falls andere Rechner das Mikrofon nutzen sollen

**Mit Docker Compose**

1. Kopieren Sie `.env.example` nach `.env`.
2. Tragen Sie Adresse und Modell für Whisper ein: `WHISPER_BASE_URL` und `WHISPER_MODEL`.
3. Tragen Sie Adresse und Modell für das LLM ein: `LLM_BASE_URL` und `LLM_MODEL`.
4. Starten Sie die App.
5. Öffnen Sie `http://localhost:8766`.

```bash
cp .env.example .env
docker compose up -d --build
```

**Whisper als Container mitstarten**

1. Starten Sie den Container.
2. Laden Sie das Modell einmal herunter. Den Befehl nennt die README.
3. Setzen Sie in der `.env` die Adresse des Containers und `WHISPER_MODEL=Systran/faster-whisper-large-v3`.
4. Starten Sie die App neu.

```bash
docker compose --profile whisper up -d
docker compose up -d
```

Ohne Grafikkarte ist dieses Modell für den Mitschnitt in Echtzeit meist zu langsam. Die App zeigt den Rückstand an und holt ihn nach dem Ende auf.

**Ollama als Container mitstarten**

1. Starten Sie den Container.
2. Laden Sie das Modell.
3. Setzen Sie in der `.env` `LLM_BASE_URL` auf den Container.
4. Starten Sie die App neu.

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull gemma4
docker compose up -d
```

**Mit fertigen Images**

```bash
DOCKERHUB_USER=<benutzer> docker compose -f docker-compose.yml -f docker-compose.hub.yml up -d
```

**Im Cluster mit Helm und Argo CD**

1. Tragen Sie in `charts/emunutesf14/values-prod.yaml` unter `whisper` und `llm` Ihre Server ein.
2. Passen Sie `repoURL` in `argocd/application.yaml` an, falls das Repository woanders liegt.
3. Legen Sie die Anwendung in Argo CD an.
4. Richten Sie eine HTTPRoute auf den Service der App ein. Sie muss Uploads bis `MAX_UPLOAD_MB` durchlassen.

**Prüfen, ob es geklappt hat**

1. Öffnen Sie die App im Browser.
2. Lesen Sie die Statuszeile oben. Sie beginnt mit „Bereit“, wenn Audio-Dienst, Whisper und LLM antworten.
3. Laden Sie eine kurze Audiodatei hoch.
4. Warten Sie auf den Status „Fertig“.

**Ohne Docker, zum Entwickeln**

Nötig sind Python 3.12 und ffmpeg. `tools/mock_ai.py` spielt Whisper und LLM vor, echte Modelle sind nicht nötig. Die Befehle stehen in der README unter „Lokale Entwicklung ohne Docker“.

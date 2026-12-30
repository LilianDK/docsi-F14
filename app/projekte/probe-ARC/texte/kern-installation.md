**Voraussetzungen**

- Docker mit Compose
- ein LLM-Server mit OpenAI-kompatibler Schnittstelle
- für den Chat das Embedding-Modell `bge-m3` auf diesem Server
- für den Reranker bis zu 3 GB Speicher und beim ersten Start Zugang zu `huggingface.co`
- ein freier Port, Standard ist 8765

**Mit Docker Compose**

1. Kopieren Sie `.env.example` nach `.env`.
2. Tragen Sie `LLM_BASE_URL` und `LLM_MODEL` ein.
3. Laden Sie bei Ollama einmal das Embedding-Modell.
4. Starten Sie die App.
5. Öffnen Sie `http://localhost:8765`.

```bash
cp .env.example .env
ollama pull bge-m3
docker compose up -d --build
```

Läuft quackflow-F14 auf demselben Rechner, setzen Sie in der `.env` einen anderen `APP_PORT`.

**Ollama als Container mitstarten**

1. Starten Sie den Container.
2. Laden Sie beide Modelle.
3. Setzen Sie in der `.env` `LLM_BASE_URL` auf den Container.
4. Starten Sie die App neu.

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull gemma4
docker compose exec ollama ollama pull bge-m3
docker compose up -d
```

**Im Cluster mit Helm und Argo CD**

1. Tragen Sie in `charts/probe-arc/values-prod.yaml` unter `llm` Ihren Server ein.
2. Legen Sie die Anwendung in Argo CD an. Die Vorlage ist `argocd/application.yaml`.
3. Richten Sie eine HTTPRoute auf den Service der App ein.
4. Setzen Sie das Zeitlimit der Route so hoch, dass eine einzelne Antwort der KI hineinpasst.

**Prüfen, ob es geklappt hat**

1. Öffnen Sie die App im Browser.
2. Lesen Sie die Statuszeile. Sie beginnt mit „Bereit“, wenn Extractor und Sprachmodell antworten.
3. Laden Sie eine kleine Unterlage hoch.
4. Warten Sie auf den Status „Fertig“.

**Ohne Docker, zum Entwickeln**

Nötig ist Python 3.12. Die Befehle stehen in der README unter „Entwicklung“. `tools/mock_llm.py` ersetzt das Sprachmodell.

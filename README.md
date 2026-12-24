# docsi-F14

Software-Dokumentation nach Zielgruppen, mit On-Prem-LLM.

docsi-F14 erfasst ein Python-Projekt vollständig und macht daraus Seiten für Anwender, Admins und Entwickler. Aussehen und
Betrieb folgen [quackflow-F14](https://github.com/LilianDK/quackflow-F14).

```
Browser ──► app (FastAPI, :8770) ──► Bestandsaufnahme   Python-Code → Module, Signaturen, Docstrings
                     ├─────────────► On-Prem-LLM        /v1/chat/completions   Übersicht → Seite je Zielgruppe
                     └─────────────► Export             Sphinx-Projekt (ZIP) → HTML, PDF, EPUB
```

## Start

```bash
cp .env.example .env        # optional: LLM_BASE_URL und LLM_MODEL vorbelegen
docker compose up -d --build
```

Dann http://localhost:8770 öffnen. Die Statusbox oben zeigt, ob das LLM erreichbar ist.

## Bedienung

1. **Projekt hochladen**: ZIP-Archiv oder einzelne `.py`-Dateien. Der Code wird nur gelesen, nie ausgeführt.
2. **Vollständigkeit prüfen**: zeigt, welche öffentlichen Module, Klassen und Funktionen keinen Docstring haben.
3. **Seiten schreiben**: je Zielgruppe von der KI schreiben lassen, prüfen, ändern und speichern.
4. **Exportieren**: Sphinx-Projekt mit den gewählten Zielgruppen, wahlweise mit vollständiger Referenz. Nicht Gewähltes ist
   nicht im Archiv. Wer eine fertige Version sehen darf, regelt der Webserver, auf dem sie liegt.

Export bauen:

```bash
pip install sphinx myst-parser
sphinx-build -b html . _build/html
```

## Grenzen

- Erfasst wird nur Python.
- Die KI sieht README, Signaturen und die erste Zeile der Docstrings, nicht den Quelltext. Ab `LLM_MAX_CHARS` Zeichen wird
  gekürzt, die App weist darauf hin.
- Keine Anmeldung: Projekte gehören zu einer zufälligen Kennung im Browser (Header `X-Workspace`). Sie trennt nur und ist
  kein Zugriffsschutz. Wer die Browserdaten löscht, findet seine Projekte nicht wieder.

## LLM anschließen

Jeder Server mit OpenAI-kompatibler Schnittstelle, z. B. Ollama, LM Studio oder vLLM. Eingestellt wird über die `.env`
(`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_VERIFY_TLS`), im Cluster über die Helm-Werte `llm.*`.

Ollama als Container mitstarten:

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull gemma4
```

Ollama kürzt lange Anfragen ohne Fehlermeldung. Bei größeren Projekten mit `OLLAMA_CONTEXT_LENGTH=16384` oder mehr starten
oder `LLM_MAX_CHARS` verkleinern.

Tracing mit Langfuse ist aus, bis `LANGFUSE_PUBLIC_KEY` und `LANGFUSE_SECRET_KEY` gesetzt sind.

## Entwicklung

```bash
pip install -r app/requirements-dev.txt
(cd app && python -m pytest -q)
(cd app && DATA_DIR=../data uvicorn main:app --port 8770 --reload)
```

Ohne Modell testen: `uvicorn tools.mock_llm:app --port 11999`, dazu `LLM_BASE_URL=http://localhost:11999/v1` und `LLM_MODEL=mock`.

- **Neue Zielgruppe**: Eintrag in `app/audiences.py`.
- **Aussehen**: `app/static/css/theme.css`.
- **Version**: `app/VERSION` hochzählen und `app/RELEASE_NOTES.md` ergänzen.
- **SBOM**: nach Änderungen an `requirements.txt` `tools/sbom.sh` ausführen (Linux/macOS, Python 3.12) und `sbom/` committen.

## Betrieb im Cluster

`docker-hub.yml` baut bei jedem Push auf `main` das Image, lädt es auf Docker Hub und schreibt den Tag in
`charts/docsif14/values-prod.yaml`. Argo CD übernimmt den Rest ([`argocd/application.yaml`](argocd/application.yaml)).

Vorher in GitHub die Secrets `DOCKERHUB_USERNAME` und `DOCKERHUB_TOKEN` anlegen. API-Schlüssel gehören nicht ins Repo:

```powershell
kubectl create namespace docsif14
kubectl -n docsif14 create secret generic docsif14-secrets --from-literal=LLM_API_KEY=...
```

## Lizenz

MIT, siehe [LICENSE](LICENSE).

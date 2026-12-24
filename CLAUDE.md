# docsi-F14

Web-App, die Python-Projekte vollständig erfasst und daraus mit einem On-Prem-LLM Dokumentation je Zielgruppe schreibt.
Export als Sphinx-Projekt (ZIP). Aufbau und Bedienung stehen in `README.md`.

## Befehle

```bash
pip install -r app/requirements-dev.txt
cd app && python -m pytest -q                            # alle Tests, ohne echte KI und ohne Docker
cd app && DATA_DIR=../data uvicorn main:app --port 8770 --reload
uvicorn tools.mock_llm:app --port 11999                  # Fake-KI: LLM_BASE_URL=http://localhost:11999/v1, LLM_MODEL=mock
helm lint charts/docsif14 -f charts/docsif14/values-prod.yaml --strict
```

## Regeln

- **Vorlage ist [quackflow-F14](https://github.com/LilianDK/quackflow-F14)**: gleiche Farben, gleicher Aufbau, gleicher Betrieb
  (FastAPI, Docker, Helm, Argo CD). Bei neuen Teilen zuerst dort nachsehen.
- Oberfläche, Kommentare, README und Release Notes auf Deutsch, mit echten Umlauten.
- Oberfläche ohne Build-Schritt und ohne Framework: HTML, CSS, JS-Module. Farben, Schrift und Abstände nur in
  `app/static/css/theme.css`, sonst die Variablen verwenden.
- Bei jeder Änderung an der App `app/VERSION` hochzählen und `app/RELEASE_NOTES.md` ergänzen.
- Neue Einstellung: `app/config.py`, `.env.example`, `docker-compose.yml`, Helm (`values.yaml`, `configmap.yaml`) zusammen ändern.
- Neue Abhängigkeit: danach `tools/sbom.sh` ausführen und `sbom/` mit committen.

## Sicherheit

- Hochgeladener Code wird nur mit `ast` gelesen, nie importiert oder ausgeführt.
- KI-Texte und Docstrings sind fremder Inhalt: in der Oberfläche immer durch `esc()`, im Export durch `safe_markdown()` bzw. Codeblöcke.
- API-Schlüssel nie ins Repo, in Logs oder Fehlermeldungen (siehe `app/llm/api_key.py`).
- `X-Workspace` trennt nur die Projekte je Browser und ist kein Zugriffsschutz.
- Bisher gibt es keine Verbindung zu einer Public Cloud. Das nicht ohne Rückfrage ändern.

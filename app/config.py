"""Einstellungen aus Umgebungsvariablen. Neue auch in .env.example, docker-compose.yml und im Helm-Chart eintragen."""
import os
from pathlib import Path

HERE = Path(__file__).parent
# Versionsnummer steht in app/VERSION (bei jeder Änderung hochzählen), Release Notes in app/RELEASE_NOTES.md
VERSION = (HERE / "VERSION").read_text(encoding="utf-8").strip()

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemma4")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "300"))
# Wie lange ein Modell vor der Antwort nachdenkt. „none“: gar nicht. Sonst füllt das Denken bei Ollama den Kontext, und die Antwort
# bricht ab. Leer = Feld nicht mitschicken
LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "none").strip()
LLM_MAX_CHARS = int(os.getenv("LLM_MAX_CHARS", "60000"))
# Zertifikat des KI-Servers prüfen (false nur bei selbstsignierten Zertifikaten im eigenen Netz)
LLM_VERIFY_TLS = os.getenv("LLM_VERIFY_TLS", "true").strip().lower() != "false"
# Kleines Embedding-Modell für die Schreibhilfe (Doppeltes finden). Leer = nur Wörter vergleichen
LLM_EMBED_MODEL = os.getenv("LLM_EMBED_MODEL", "bge-m3").strip()
LLM_EMBED_BASE_URL = (os.getenv("LLM_EMBED_BASE_URL", "").strip() or LLM_BASE_URL).rstrip("/")
# Reranker für „Buch fragen“: Server mit /v1/rerank (llama.cpp, vLLM) oder /rerank (Text Embeddings Inference). Leer = keiner
LLM_RERANK_BASE_URL = os.getenv("LLM_RERANK_BASE_URL", "").strip().rstrip("/")
LLM_RERANK_MODEL = os.getenv("LLM_RERANK_MODEL", "bge-reranker-v2-m3").strip()
# Nur zum Ausprobieren auf dem eigenen Rechner: Name des Kontos, mit dem man ohne Anmeldung alles darf. Leer = Anmeldung nötig.
# Gilt nur über localhost (siehe local_mode.py) und fehlt deshalb mit Absicht in docker-compose.yml und im Helm-Chart
LOCAL_ACCOUNT = os.getenv("LOCAL_ACCOUNT", "").strip()[:60]
# Ohne Anmeldung auch im Netz: Wer die Adresse erreicht, darf alles lesen, ändern und löschen. Nur in einem abgeschotteten Netz einschalten
OPEN_ACCESS = os.getenv("OPEN_ACCESS", "false").strip().lower() == "true"
if OPEN_ACCESS:
    LOCAL_ACCOUNT = LOCAL_ACCOUNT or "Team"
DATA_DIR = os.getenv("DATA_DIR", "./data")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "50"))

# Abruf von Code aus GitLab oder GitHub. Freigegebene Server mit Komma getrennt, leer = jeder, den ein Administrator einträgt
REPO_HOSTS = [h.strip().lower() for h in os.getenv("REPO_HOSTS", "").split(",") if h.strip()]
REPO_VERIFY_TLS = os.getenv("REPO_VERIFY_TLS", "true").strip().lower() != "false"
# Zertifikat der eigenen Zertifizierungsstelle (PEM-Datei), wenn der Git-Server eins davon nutzt
REPO_CA_FILE = os.getenv("REPO_CA_FILE", "").strip()

# Langfuse-Tracing (optional; aktiv, sobald Public und Secret Key gesetzt sind)
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_BASE_URL = os.getenv("LANGFUSE_BASE_URL", os.getenv("LANGFUSE_HOST", "http://localhost:3000"))
LANGFUSE_ENVIRONMENT = os.getenv("LANGFUSE_ENVIRONMENT", "default")
# Nur bei true gehen auch Prompts und Antworten an Langfuse, also Texte aus den Büchern. Sonst nur Dauer, Tokens, Modell und Status
LANGFUSE_LOG_CONTENT = os.getenv("LANGFUSE_LOG_CONTENT", "false").strip().lower() == "true"
TRACING_ENABLED = bool(LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY)

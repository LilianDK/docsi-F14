"""docsi-F14 · Software-Dokumentation als Bücher: Web-Oberfläche und API.

Aufbau:
  api/              Endpunkte: accounts, projects, writing, comments, covers, layouts, releases, chat, limit, inbox, concepts, outline, sheets
  auth.py           Konten, Passwörter, Sitzungen
  books.py          Bücher zusammensetzen und Rechte prüfen (jeder Zugriff auf Inhalte)
  book_template.py  Kapitel und Abschnitte der Bücher, nach DITA typisiert
  concepts.py       Begriffsmodell: Begriffe, Arten und Beziehungen, je Buch und je Sprache
  code_facts.py     Was im Code steht und was sich zwischen zwei Ständen geändert hat, ohne KI
  conflicts.py      Zu einer Aussage betroffene Stellen finden und einordnen
  changes.py        Änderungen zwischen zwei Releases
  sbom.py           Softwarebestandteile aus CycloneDX, SPDX oder Lock-Dateien
  fill.py           Bücher der Zielgruppen initial aus der vollständigen Dokumentation befüllen
  tasks.py          Aufgaben für andere Bücher, wenn sich die vollständige Dokumentation ändert
  translate.py      Bücher übersetzen, Absatz für Absatz
  both_ways.py      Deutsch und Englisch gleichwertig: Weg zurück ins Original, Kommentare, Herkunft
  work.py           Arbeit im Hintergrund dafür
  outline.py        Eigener Aufbau eines Buchs, die Vorlage ist nur der Anfang
  links.py          Links im Text und Nummerierung
  database.py       SQLite im Datenordner
  inbox.py          Eingang: Ergebnisse aus Besprechungen und Verweise darauf, nur in der Working Version
  inventory.py      Python-Projekt vollständig erfassen (nur lesen, nie ausführen)
  llm/              Aufrufe an die interne KI (Prompts, HTTP)
  repos.py          Stand eines Branches von GitLab oder GitHub holen
  new_terms.py      Neue Begriffe in der Dokumentation finden und im Eingang vorschlagen
  rag.py            Suche für „Buch fragen“: Wörter, Bedeutung, Begriffsmodell, Reranker
  sheets.py         Delta-Sheets: Änderung im Code, Auswirkung auf die Dokumentation, Vorschlag
  similar.py        Schreibhilfe: Doppeltes finden, Links vorschlagen, dazu paragraphs.py (Absätze) und vectors.py (Bedeutung)
  style.py          Schreibhilfe: klare Sprache, Wortliste
  local_mode.py     Ausprobieren auf dem eigenen Rechner ohne Anmeldung
  sphinx_export.py  Buch als Sphinx-Projekt (ZIP)
  tables.py         Tabellen: Format, Text daraus, Umwandlung für KI und Export
  static/           Oberfläche (Aussehen: static/design)
"""
import asyncio
import json
import logging
import os
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import auth
import books
import inventory
import llm
import local_mode
import packages
import tables
import tracing
import vectors
import work
from api import accounts, chat, check, comments, concepts, covers, inbox, layouts, limit, new_terms, outline, projects, releases, sbom, sheets, tasks, translations, writing
from api.common import Account
from config import HERE, LOCAL_ACCOUNT, VERSION
from sbom import SbomError

SBOM = HERE / "sbom.cdx.json"   # erzeugt von tools/sbom.py
BUILD = os.getenv("APP_BUILD", "").strip()  # im Cluster der Image-Tag (sha-…), nur in /api/health


async def empty_trash():
    """Stündlich endgültig löschen, was zu lange im Papierkorb liegt."""
    while True:
        try:
            await asyncio.to_thread(books.empty_trash)
        except Exception:   # zum Beispiel eine gesperrte Datenbank: In einer Stunde kommt der nächste Versuch
            logging.getLogger("docsi").exception("Papierkorb nicht geleert")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    local_mode.refuse_network()
    auth.announce_setup()
    books.first_audiences()
    packages.supply()
    jobs = [asyncio.create_task(empty_trash()), asyncio.create_task(work.loop())]
    yield
    for job in jobs:
        job.cancel()
    tracing.flush()  # offene Langfuse-Traces beim Beenden senden


# FastAPIs eigenes Tracing bleibt aus: Es würde sich an Langfuse hängen und jeden Aufruf der App dort eintragen.
app = FastAPI(title="docsi-F14", version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None,
              telemetry={"tracing": False})


@app.exception_handler(auth.AuthError)
async def auth_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.exception_handler(books.NotFound)
async def not_found(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(books.Conflict)
async def conflict(_request, exc):
    return JSONResponse({"detail": str(exc), "current": exc.current}, status_code=409)


@app.exception_handler(inventory.InventoryError)
async def inventory_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(SbomError)
async def sbom_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(packages.PackageError)
async def package_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(tables.TableError)
async def table_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


for part in (accounts, projects, writing, comments, covers, layouts, releases, chat, check, limit, inbox, concepts, sheets, new_terms, outline, sbom, tasks, translations):
    app.include_router(part.router)


# ---------- Status ----------
@app.get("/healthz")
def healthz():
    """Leichter Lebenszeichen-Check für Kubernetes (prüft die KI nicht)."""
    return {"status": "ok"}


@app.get("/api/health")
async def health(_account: Account):
    return {"app": "ok", "version": VERSION, "build": BUILD, "tracing": tracing.enabled(), "embed": await vectors.status(), "embed_model": llm.embed_model(), **await llm.check(llm.settings())}


@app.get("/api/about")
def about(_account: Account):
    """Was in jeder Version von docsi neu ist (neueste zuerst) und woraus die App besteht."""
    english = dict(release_notes("RELEASE_NOTES.en.md"))
    parts = json.loads(SBOM.read_text(encoding="utf-8"))["components"]
    return {"version": VERSION, "versions": [{"version": v, "text": text, "text_en": english.get(v)} for v, text in release_notes("RELEASE_NOTES.md")],
            "parts": [{"name": p["name"], "version": p["version"], "license": sbom_license(p)} for p in parts]}


def release_notes(file: str) -> list[tuple[str, str]]:
    """Version und Text, neueste zuerst."""
    notes = (HERE / file).read_text(encoding="utf-8")
    return [(v, text.strip()) for v, text in re.findall(r"^### (\d[\d.]*)\n(.*?)(?=^##|\Z)", notes, re.M | re.S)]


def sbom_license(part: dict) -> str:
    entry = part["licenses"][0]
    return entry.get("expression") or entry["license"].get("id") or entry["license"]["name"]


@app.get("/api/sbom")
def sbom(_account: Account):
    return FileResponse(SBOM, media_type="application/vnd.cyclonedx+json", filename=f"docsi-f14-{VERSION}.cdx.json")


# ---------- Oberfläche ----------
CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'none'")
# draw.io läuft in einem abgeschotteten Rahmen (js/draw.js) ohne Zugriff auf die Seite und die Anmeldung. Laden darf es nur die eigenen Dateien
DRAWIO = "/vendor/drawio/"
DRAWIO_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; "
              "connect-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'; sandbox allow-scripts allow-modals")


@app.middleware("http")
async def protect(request: Request, call_next):
    """Schreibende Aufrufe nur aus der eigenen Oberfläche: Fremde Seiten können diesen Header nicht setzen."""
    # Der Eingang für bloodhound prüft einen eigenen Schlüssel und liest nichts aus. Er geht auch aus einem Container auf demselben Rechner
    intake = request.url.path == "/api/intake" or request.url.path.startswith("/api/intake/")
    if LOCAL_ACCOUNT and not intake and not local_mode.allowed(request):
        return JSONResponse({"detail": "Diese App läuft ohne Anmeldung und ist nur auf dem eigenen Rechner über localhost erreichbar."}, status_code=403)
    if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD") and request.headers.get("x-docsi") != "1":
        return JSONResponse({"detail": "Aufruf nicht erlaubt."}, status_code=403)
    response = await call_next(request)
    response.headers.update({"X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin"})
    drawio = request.url.path.startswith(DRAWIO)
    response.headers.setdefault("Content-Security-Policy", DRAWIO_CSP if drawio else CSP)
    if drawio:
        response.headers["Access-Control-Allow-Origin"] = "*"   # der Rahmen hat keine eigene Herkunft. Hier liegen nur öffentliche Dateien
    # Oberflächen-Dateien immer neu prüfen, damit nach einem Update kein alter Stand gemischt wird. API-Antworten nie zwischenspeichern
    response.headers.setdefault("Cache-Control", "no-store" if request.url.path.startswith("/api/") else "no-cache")
    return response


app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="static")

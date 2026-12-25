"""Vergleich nach Bedeutung: Vektoren der Absätze aus einem kleinen Embedding-Modell auf dem KI-Server (LLM_EMBED_MODEL).

Fehlt das Modell oder trennt es Doppeltes nicht gut genug von Verwandtem, vergleicht die Schreibhilfe nur Wörter.
"""
import array
import asyncio
import json
import logging
import math
from collections import OrderedDict
from pathlib import Path

import database as db
import llm
import paragraphs

MIN_FOUND = .6     # so viele der doppelten Beispiele muss ein Modell erkennen, sonst zählt es nicht
INDEX_DELAY = 5    # Sekunden nach dem Speichern, damit schnelles Tippen nicht jedes Mal rechnet
EXAMPLES = json.loads((Path(__file__).parent / "similar_examples.json").read_text(encoding="utf-8"))

_log = logging.getLogger(__name__)
_memory: OrderedDict[tuple[str, str], array.array] = OrderedDict()   # (Modell, Hash) -> Vektor der Länge 1
_limits: dict[str, float | None] = {}   # Modell -> Schwelle, None = trennt Doppeltes nicht gut genug von Verwandtem
also: list = []                         # weitere Aufgaben nach dem Speichern: async def job(project)
_waiting: dict[str, asyncio.Task] = {}  # Projekt -> geplante Aktualisierung


def _remember(model: str, key: str, vector: array.array) -> None:
    _memory[model, key] = vector
    _memory.move_to_end((model, key))
    while len(_memory) > 5000:
        _memory.popitem(last=False)


async def of(texts: dict[str, str]) -> dict[str, array.array]:
    """Hash -> Vektor. Rechnet nur, was noch nicht im Speicher liegt. Wirft llm.EmbedError."""
    model = llm.embed_model()
    missing = {k: t for k, t in texts.items() if (model, k) not in _memory}
    if missing:
        for key, vector in zip(missing, await llm.embed(list(missing.values()))):
            length = math.sqrt(math.sumprod(vector, vector)) or 1.0
            _remember(model, key, array.array("f", (v / length for v in vector)))
    return {k: _memory[model, k] for k in texts if (model, k) in _memory}


async def limit() -> float | None:
    """Schwelle für dieses Modell. Jedes Modell verteilt seine Werte anders, deshalb misst die App sie an den Beispielen."""
    model = llm.embed_model()
    if model not in _limits:
        pairs = [p for kind in EXAMPLES.values() for p in kind]
        found = await of({paragraphs.key(t): t for p in pairs for t in p})
        score = {k: [math.sumprod(found[paragraphs.key(a)], found[paragraphs.key(b)]) for a, b in EXAMPLES[k]] for k in EXAMPLES}
        least = max(score["verwandt"]) + .01
        good = sum(s >= least for s in score["doppelt"]) >= MIN_FOUND * len(score["doppelt"])
        _limits[model] = least if good else None
        if not good:
            _log.warning("Das Embedding-Modell %s unterscheidet Doppeltes nicht gut genug. Die Schreibhilfe vergleicht nur Wörter.", model)
    return _limits[model]


async def status() -> str:
    """Für die Seite Projekte: ok, weak (Modell trennt zu schlecht), off, missing oder error."""
    found = await llm.embed_check()
    try:
        return "weak" if found == "ok" and await limit() is None else found
    except llm.EmbedError:
        return "error"


def stored(c, project: str, model: str) -> dict[str, array.array]:
    rows = c.execute("SELECT hash, data FROM vectors WHERE project = ? AND model = ?", (project, model))
    return {r["hash"]: array.array("f", r["data"]) for r in rows}


async def index(project: str) -> None:
    """Vektoren aller Absätze eines Projekts auf den Stand der Texte bringen. Zugriff darauf hat nur diese Datei."""
    model = llm.embed_model()

    def look():
        with db.read() as c:
            texts = [r["text"] for r in c.execute("SELECT text FROM topics WHERE project = ?", (project,))]
            return {paragraphs.key(r): r for t in texts for _, r in paragraphs.comparable(t)}, {r["hash"] for r in c.execute(
                "SELECT hash FROM vectors WHERE project = ? AND model = ?", (project, model))}

    def store(new: dict, wanted: set):
        with db.write() as c:
            if not c.execute("SELECT 1 FROM projects WHERE id = ?", (project,)).fetchone():
                return
            old = {r["hash"] for r in c.execute("SELECT DISTINCT hash FROM vectors WHERE project = ?", (project,))} - wanted
            c.executemany("DELETE FROM vectors WHERE project = ? AND hash = ?", [(project, h) for h in old])
            c.executemany("INSERT OR REPLACE INTO vectors (project, model, hash, data) VALUES (?, ?, ?, ?)",
                          [(project, model, h, v.tobytes()) for h, v in new.items()])

    texts, have = await asyncio.to_thread(look)
    missing = [h for h in texts if h not in have]
    for start in range(0, len(missing), 64):   # in Stücken, damit bei einem Abbruch nicht alles verloren ist
        part = await of({h: texts[h] for h in missing[start:start + 64]})
        await asyncio.to_thread(store, part, set(texts))
    if have - set(texts):
        await asyncio.to_thread(store, {}, set(texts))


def index_later(project: str) -> None:
    """Im Hintergrund, kurz nach dem Speichern. Mehrere Änderungen hintereinander zählen als eine."""
    if project in _waiting:
        return

    async def run():
        await asyncio.sleep(INDEX_DELAY)
        _waiting.pop(project, None)
        try:
            for job in (index, *also) if llm.embed_ready() else also:
                await job(project)
        except llm.EmbedError:
            pass   # steht im Status auf der Seite Projekte, die Schreibhilfe vergleicht solange Wörter
        except Exception:
            _log.exception("Vektoren konnten nicht aktualisiert werden")
    _waiting[project] = asyncio.create_task(run())

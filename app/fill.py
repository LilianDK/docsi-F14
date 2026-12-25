"""Initial befüllen: Die KI schreibt die leeren Abschnitte eines Buchs einmalig aus der vollständigen Dokumentation, passend zur Zielgruppe.

Vorhandener Text bleibt immer. Was die KI schreibt, gilt als Entwurf, bis es jemand als geprüft markiert. Die benutzten Abschnitte der
vollständigen Dokumentation bleiben gemerkt, damit tasks.py bei Änderungen weiß, wen sie betreffen.
Der Auftrag steht in der Tabelle fills und geht nach einem Neustart weiter (work.py).
"""
import asyncio
import json
import logging
import re

import books
import database as db
import links
import llm
import rag
import style
import tables
from api.common import LLM_ERRORS
from book_template import CORE_ID

_running: dict[str, asyncio.Task] = {}   # Projekt -> laufender Auftrag
_log = logging.getLogger(__name__)
_NUMBER = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])")


def _require(c, account: dict, project: str, book: str) -> None:
    """Die Texte kommen aus der vollständigen Dokumentation. Wer sie nicht lesen darf, bekommt sie auch nicht über die KI."""
    books.require(c, account, project, book, books.EDIT)
    books.project_row(c, project)
    if book == CORE_ID:
        raise books.Conflict("Die vollständige Dokumentation ist die Quelle und lässt sich nicht aus sich selbst befüllen.")
    if books.levels(c, account, project).get(CORE_ID, 0) < books.COMMENT:
        raise books.NotFound("Die KI schreibt auf Grundlage der vollständigen Dokumentation. Dafür fehlt Ihnen das Leserecht.")


def _empty(topic: dict) -> bool:
    return not topic["text"].strip() and not topic.get("tables")


def _fits(book: str, topic: dict, parents: set[str]) -> bool:
    """Vorausgewählt sind Abschnitte mit eigenem Inhalt. Angaben zum Produkt und die SBOM kennt die KI nicht."""
    return topic["id"] not in parents and not topic["id"].startswith((f"{book}-produkt", f"{book}-sbom"))


# ---------- Auftrag ----------
def overview(c, account: dict, project: str, book: str) -> dict:
    """{topics: [{id, nr, title, empty, chosen, status, note}], running, source}. source: so viele Abschnitte der vollständigen Dokumentation haben Text."""
    _require(c, account, project, book)
    rows = {r["topic"]: r for r in c.execute("SELECT * FROM fills WHERE project = ? AND book = ?", (project, book))}
    flat = links.flat(books.working(c, project, book))
    parents = {t["parent"] for t in flat}
    topics = [{**{k: t[k] for k in ("id", "nr", "title")}, "empty": _empty(t), "chosen": _empty(t) and _fits(book, t, parents),
               "status": rows[t["id"]]["status"] if t["id"] in rows else "", "note": rows[t["id"]]["note"] if t["id"] in rows else ""} for t in flat if t["id"] != f"{book}-sbom"]
    return {"topics": topics, "running": sum(t["status"] == "waiting" for t in topics),
            "source": sum(not _empty(t) for t in links.flat(books.working(c, project, CORE_ID)))}


def start(c, account: dict, project: str, book: str, topics: list[str]) -> None:
    _require(c, account, project, book)
    known = {t["id"]: t for t in links.flat(books.working(c, project, book))}
    if any(t not in known for t in topics):
        raise books.NotFound("Diesen Abschnitt gibt es nicht.")
    if all(_empty(t) for t in links.flat(books.working(c, project, CORE_ID))):
        raise books.Conflict("In der vollständigen Dokumentation steht noch kein Text. Daraus kann die KI nichts schreiben.")
    for t in topics:
        if _empty(known[t]):
            c.execute("INSERT OR REPLACE INTO fills (project, book, topic, status, who, at) VALUES (?, ?, ?, 'waiting', ?, ?)", (project, book, t, account["id"], db.now()))


def stop(c, account: dict, project: str, book: str) -> None:
    books.require(c, account, project, book, books.EDIT)
    c.execute("DELETE FROM fills WHERE project = ? AND book = ? AND status = 'waiting'", (project, book))


def checked(c, account: dict, project: str, topic: str) -> None:
    """Eine Person hat den Entwurf geprüft."""
    books.require(c, account, project, books.book_of_topic(c, project, topic), books.EDIT)
    c.execute("UPDATE fills SET checked = ?, who = ? WHERE project = ? AND topic = ? AND status = 'done'", (db.now(), account["id"], project, topic))


def drafts(c, project: str, levels: dict[str, int], topics: dict[str, dict]) -> dict[str, dict]:
    """Ungeprüfte Entwürfe für die Oberfläche: {Abschnitt: {note, sources}}. Quellen sieht nur, wer die vollständige Dokumentation lesen darf."""
    core = levels.get(CORE_ID, 0) >= books.COMMENT
    return {r["topic"]: {"note": r["note"] if core else "", "sources": [{"id": i, **topics[i]} for i in json.loads(r["sources"]) if i in topics] if core else []}
            for r in open_drafts(c, project) if levels.get(r["book"], 0) >= books.COMMENT}


def open_drafts(c, project: str) -> list:
    """Entwürfe, in denen noch Text steht und die niemand geprüft hat."""
    return c.execute("SELECT f.* FROM fills f JOIN topics t ON t.project = f.project AND t.id = f.topic WHERE f.project = ? AND f.status = 'done' AND f.checked IS NULL "
                     "AND (TRIM(t.text) != '' OR t.tables != '[]')", (project,)).fetchall()


# ---------- Schreiben im Hintergrund ----------
def later(project: str) -> None:
    if project not in _running:
        _running[project] = task = asyncio.create_task(_work(project))
        task.add_done_callback(lambda _: _running.pop(project, None))


def _next(project: str) -> dict | None:
    with db.read() as c:
        row = c.execute("SELECT * FROM fills WHERE project = ? AND status = 'waiting' ORDER BY at, rowid LIMIT 1", (project,)).fetchone()
        who = row and c.execute("SELECT id, name, admin FROM accounts WHERE id = ? AND active = 1", (row["who"],)).fetchone()
        if not row:
            return None
        found = {"row": dict(row), "account": {**dict(who), "admin": bool(who["admin"])} if who else None}
        try:
            if not who:
                raise books.NotFound("Das Konto, das den Auftrag gegeben hat, gibt es nicht mehr.")
            _require(c, found["account"], project, row["book"])
            book = books.working(c, project, row["book"])
            topic = next((t for t in links.flat(book) if t["id"] == row["topic"]), None)
            if not topic or not _empty(topic):
                raise books.NotFound("Inzwischen steht dort Text oder der Abschnitt ist nicht mehr im Buch.")
        except (books.NotFound, books.Conflict) as exc:
            return {**found, "problem": str(exc)}
        hint = next(t["hint"] for t in links.flat(books.templates(c, project)[row["book"]]) if t["id"] == row["topic"])
        return {**found, "problem": "", "book": book, "topic": topic, "hint": hint, "core": books.working(c, project, CORE_ID), "settings": rag.load(c),
                "graph": rag.graph_of(c, found["account"], project, CORE_ID), "terms": books.vocabulary(c, project)}


async def _work(project: str) -> None:
    while todo := await asyncio.to_thread(_next, project):
        row, result = todo["row"], {"status": "failed", "note": todo["problem"]}
        over = False
        if not todo["problem"]:
            try:
                result = await _write(project, todo)
            except (*LLM_ERRORS, llm.EmbedError, llm.RerankError) as exc:
                result["note"] = llm.error_text(exc, llm.settings()) if isinstance(exc, LLM_ERRORS) else str(exc)
                over = not isinstance(exc, llm.LLMAnswerError)   # antwortet die KI nicht, scheitern die übrigen genauso
            except Exception:   # Ein Abschnitt darf die übrigen nicht aufhalten
                _log.exception("Abschnitt konnte nicht befüllt werden")
                result["note"] = "Das Schreiben ist fehlgeschlagen."
        await asyncio.to_thread(_store, project, row, todo["account"], result, over)


async def _write(project: str, todo: dict) -> dict:
    topic, core = todo["topic"], todo["core"]
    found = await rag.prepare(project, core, [], todo["graph"], None, f"{topic['title']}. {todo['hint']}", "", todo["settings"], used=6_000)
    messages = llm.fill_messages(todo["book"], topic, todo["hint"], found["content"], style.limit(topic["type"]), todo["terms"])
    answer = await llm.ask("llm-fill-section", messages, llm.settings(), topic=topic["id"])
    return read(answer["text"], core)


def read(answer: str, core: dict) -> dict:
    """Antwort prüfen: {status, note, text, tables, sources}. Links fallen weg, sie zeigen in das andere Buch."""
    sources, left, lines = [], "", []
    numbers = {t["nr"]: t["id"] for t in links.flat(core)}
    for line in answer.strip().split("\n"):
        plain = line.strip().strip("*_ ")
        if re.match(r"Quellen?\**:", plain):
            sources = list(dict.fromkeys(numbers[n] for n in _NUMBER.findall(plain) if n in numbers))
        elif re.match(r"Weggelassen\**:", plain):
            left = plain.split(":", 1)[1].strip("* ")
        else:
            lines.append(line)
    text = links.LINK.sub(lambda m: m[1] if m[2][0] == "#" else m[0], "\n".join(lines)).strip()
    if not text or re.fullmatch(r"\W*NICHTS\W*", text):
        return {"status": "nothing", "note": "Dazu steht in der vollständigen Dokumentation nichts."}
    text, new = tables.from_markdown(text, 0)
    note = f"Bewusst weggelassen: {left[:300]}" if left and left.casefold().strip(". ") not in ("nichts", "keine", "-") else ""
    return {"status": "done", "note": note, "text": text, "tables": new, "sources": sources}


def _store(project: str, row: dict, account: dict | None, result: dict, over: bool) -> None:
    with db.write() as c:
        if not c.execute("SELECT 1 FROM fills WHERE project = ? AND topic = ? AND status = 'waiting' AND at = ?", (project, row["topic"], row["at"])).fetchone():
            return   # inzwischen angehalten
        if result["status"] == "done":
            now = c.execute("SELECT title, text, tables, rev FROM topics WHERE project = ? AND id = ?", (project, row["topic"])).fetchone()
            try:
                if now and (now["text"].strip() or now["tables"] != "[]"):
                    raise books.Conflict("Inzwischen steht dort Text oder der Abschnitt ist nicht mehr im Buch.")
                _require(c, account, project, row["book"])
                books.save_topic(c, account, project, row["topic"], now["title"] if now else "", result["text"], result["tables"], now["rev"] if now else 0)
            except (books.NotFound, books.Conflict) as exc:
                result = {"status": "failed", "note": str(exc)}
        c.execute("UPDATE fills SET status = ?, note = ?, sources = ? WHERE project = ? AND topic = ?",
                  (result["status"], result["note"][:500], db.dumps(result.get("sources", [])), project, row["topic"]))
        if over:
            c.execute("UPDATE fills SET status = 'failed', note = ? WHERE project = ? AND status = 'waiting'", (result["note"][:500], project))

"""Buch fragen, dazu für Administratoren die Einstellungen der Suche und ein Testfeld, das jeden Schritt zeigt."""
from typing import Annotated, Literal

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, StringConstraints

import books
import changes
import config
import database as db
import llm
import rag
import vectors
from api.common import LLM_ERRORS, Account, Admin, Id, Key, llm_failed

router = APIRouter()


class Turn(BaseModel):
    role: Literal["user", "assistant"]  # von wem die Nachricht ist: Person oder KI
    content: str = Field(max_length=20_000)  # Text der Nachricht


class Scope(BaseModel):
    question: str = Field(min_length=1, max_length=2000)  # Frage an das Buch
    release: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")  # Release, das gefragt wird, None = Working Version
    topics: list[Annotated[str, StringConstraints(max_length=80)]] = Field([], max_length=500)   # leer: das ganze Buch
    comments: Literal["no", "with", "only"] = "no"   # nur in der Working Version


class Question(Scope):
    history: list[Turn] = Field([], max_length=12)  # bisherige Nachrichten für Rückfragen


def _collect(account: dict, project: str, book: str, body: Scope) -> dict:
    """Alles, was die Frage sehen darf. Der Server liest es nach der Rechteprüfung selbst, nur aus diesem einen Buch."""
    with db.read() as c:
        content, version, frozen = books.content(c, account, project, book, body.release)
        only, comments = rag.within(content, body.topics), "no" if frozen else body.comments
        return {"book": content, "version": version, "only": only, "text": comments != "only",
                "extra": rag.comments(c, project, content, only) if comments != "no" else [],
                "graph": frozen and rag.frozen_graph(content) or rag.graph_of(c, account, project, book), "facts": not frozen or bool(content.get("concepts")),
                "delta": changes.as_text(frozen["changes"]) if frozen else None, "settings": rag.load(c)}


async def _prepare(project: str, found: dict, question: str, before: str, settings: rag.Settings, used: int = 0) -> dict:
    if not found["facts"]:   # Ein Release ohne eigenes Begriffsmodell: Das heutige hilft nur beim Finden
        settings = settings.model_copy(update={"facts": False})
    return await rag.prepare(project, found["book"], found["extra"], found["graph"], found["delta"], question, before, settings, found["only"], found["text"], used)


def _recent(history: list[Turn], room: int) -> list[dict]:
    """Die letzten Nachrichten, die zusammen in room Zeichen passen, beginnend mit einer Frage."""
    out = []
    for t in reversed(history):
        room -= len(t.content)
        if room < 0:
            break
        out.insert(0, t.model_dump())
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


@router.post("/api/projects/{project_id}/books/{book}/chat")
async def chat(project_id: Id, book: Key, body: Question, account: Account):
    """Frage zu genau einem Buch."""
    found = await run_in_threadpool(_collect, account, project_id, book, body)
    if not found["text"] and not found["extra"]:
        return {"text": "Hier gibt es keine Kommentare.", "read": [], "part": False, "cut_off": False}
    settings = rag.model_settings(found["settings"])
    history = _recent(body.history, await llm.room(settings) // 4)
    before = next((t.content for t in reversed(body.history) if t.role == "user"), "")
    ready = await _prepare(project_id, found, body.question, before, found["settings"], len(body.question) + sum(len(t["content"]) for t in history))
    messages = llm.chat_messages(found["book"]["title"], found["version"], ready["content"], ready["part"], history, body.question)
    try:
        answer = await llm.ask("llm-book-chat", messages, settings, book=book, part=ready["part"])
    except LLM_ERRORS as exc:
        raise llm_failed(exc, settings) from exc
    return {**answer, "part": ready["part"], "read": list(dict.fromkeys(ready["spots"][i]["nr"] for i in sorted(ready["picked"])))}


# ---------- Einstellungen und Testfeld ----------
@router.get("/api/rag")
async def get_rag(_admin: Admin):
    def look():
        with db.read() as c:
            return rag.load(c)
    return {"settings": await run_in_threadpool(look), "defaults": rag.Settings(), "models": await llm.models(llm.settings()),
            "standard": {"embed": config.LLM_EMBED_MODEL, "answer": config.LLM_MODEL, "rerank_model": config.LLM_RERANK_MODEL}, "reranker": llm.rerank_ready()}


@router.put("/api/rag")
def put_rag(body: rag.Settings, _admin: Admin):
    with db.write() as c:
        rag.save(c, body)
    return body


class Trial(Scope):
    settings: rag.Settings  # Einstellungen der Suche, die ausprobiert werden
    answer: bool = False  # auch die KI antworten lassen, sonst nur suchen


@router.post("/api/projects/{project_id}/books/{book}/search")
async def try_search(project_id: Id, book: Key, body: Trial, account: Admin):
    """Eine Frage mit diesen Einstellungen suchen, ohne sie zu speichern: {with, without}, jeweils mit allen Schritten. without ist die Suche ohne Graph."""
    found = await run_in_threadpool(_collect, account, project_id, book, body)

    async def run(settings: rag.Settings) -> dict:
        ready = await _prepare(project_id, found, body.question, "", settings.model_copy(update={"whole": 0}))
        spots = [{"topic": s["topic"], "nr": s["nr"], "title": s["title"], "kind": s["kind"], "text": s["text"][:400]} for s in ready["spots"]]
        used = sorted({h["spot"] for step in ready["steps"] for h in step["hits"]} | set(ready["picked"]))
        result = {"steps": ready["steps"], "picked": ready["picked"], "spots": {i: spots[i] for i in used}, "total": len(spots), "chars": len(ready["content"])}
        if body.answer:
            asked = rag.model_settings(settings)
            try:
                messages = llm.chat_messages(found["book"]["title"], found["version"], ready["content"], True, [], body.question)
                result["answer"] = (await llm.ask("llm-book-chat", messages, asked, book=book, part=True))["text"]
            except LLM_ERRORS as exc:
                raise llm_failed(exc, asked) from exc
        return result
    first = await run(body.settings)
    return {"with": first, "without": await run(body.settings.model_copy(update={"graph": False})) if body.settings.graph else None}


@router.post("/api/projects/{project_id}/index", status_code=202)
async def rebuild(project_id: Id, _admin: Admin):
    """Nach einem neuen Embedding-Modell oder einer anderen Länge: Vektoren im Hintergrund neu rechnen."""
    vectors.index_later(project_id)
    return {}

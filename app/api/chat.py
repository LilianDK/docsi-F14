"""Buch fragen."""
from typing import Literal

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

import books
import changes
import database as db
import llm
from api.common import LLM_ERRORS, Account, Id, Key, llm_failed

router = APIRouter()


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20_000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[Turn] = Field([], max_length=12)
    release: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")


@router.post("/api/projects/{project_id}/books/{book}/chat")
async def chat(project_id: Id, book: Key, body: Question, account: Account):
    """Frage zu genau einem Buch. An die KI geht nur dessen Inhalt, den der Server nach der Rechteprüfung selbst liest."""
    def collect():
        with db.read() as c:
            content, version, frozen = books.content(c, account, project_id, book, body.release)
        return llm.chat_messages(content, version, changes.as_text(frozen["changes"]) if frozen else None,
                                 [t.model_dump() for t in body.history], body.question)
    messages, truncated = await run_in_threadpool(collect)
    settings = llm.settings()
    try:
        return {**await llm.ask("llm-book-chat", messages, settings, book=book, truncated=truncated), "truncated": truncated}
    except LLM_ERRORS as exc:
        raise llm_failed(exc, settings) from exc

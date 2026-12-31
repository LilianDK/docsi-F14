"""Prüfung vor dem Release."""
from fastapi import APIRouter
from pydantic import BaseModel, Field

import check
import database as db
import llm
from api.common import LLM_ERRORS, Account, Id, Key, llm_failed

router = APIRouter()


@router.get("/api/projects/{project_id}/books/{book}/check")
async def run_check(project_id: Id, book: Key, account: Account):
    return await check.run(account, project_id, book)


@router.post("/api/projects/{project_id}/books/{book}/check/{key}/verdict")
async def judge_pair(project_id: Id, book: Key, key: Id, account: Account):
    """Das große Modell beurteilt zwei ähnliche Absätze. Am Text ändert sich nichts."""
    try:
        return await check.judge(account, project_id, book, key)
    except LLM_ERRORS as exc:
        raise llm_failed(exc, llm.settings()) from exc


class Reason(BaseModel):
    reason: str = Field(max_length=500)  # Begründung, warum der Punkt so bleibt, leer = wieder offen


@router.put("/api/projects/{project_id}/books/{book}/check/{key}")
def leave_point(project_id: Id, book: Key, key: Id, body: Reason, account: Account):
    with db.write() as c:
        check.leave(c, account, project_id, book, key, body.reason.strip())
    return {}

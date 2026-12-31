"""Token-Grenze des Sprachmodells, für Administratoren: ansehen, einstellen und auf dem Rechner prüfen."""
import secrets
import time
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import AfterValidator, BaseModel, Field

import database as db
import llm
from api.common import LLM_ERRORS, Admin, llm_failed
from llm import limit

router = APIRouter()


def _known(value: int) -> int:
    if 0 < value < limit.LOWEST:
        raise ValueError("zu klein")
    return value


class Limit(BaseModel):
    context: Annotated[int, Field(ge=0, le=limit.HIGHEST), AfterValidator(_known)]  # Token je Anfrage samt Antwort, 0: wie am Server eingestellt


async def _state(s) -> dict:
    """context: eingestellt. applied: docsi kann den Wert mitschicken. now: Grenze, die gerade gilt. most: was das Modell höchstens kann. chars: so viel passt."""
    now = await limit.limit(s)
    return {"context": s.context, "applied": await limit.is_ollama(s), "now": now, "most": await limit.highest(s), "chars": limit.chars(now), "model": s.model,
            "suggested": limit.SUGGESTED, "lowest": limit.LOWEST, "highest": limit.HIGHEST}


@router.get("/api/llm-limit")
async def get_limit(_admin: Admin):
    return await _state(await run_in_threadpool(llm.settings))


@router.put("/api/llm-limit")
async def put_limit(body: Limit, _admin: Admin):
    def store():
        with db.write() as c:
            limit.save(c, body.context)
        return llm.settings()
    return await _state(await run_in_threadpool(store))


@router.post("/api/llm-limit/test")
async def try_limit(body: Limit, _admin: Admin):
    """Schickt einen langen Text, an dessen Anfang ein Kennwort steht. Nennt die KI es, hat sie den Anfang noch gelesen. Gespeichert wird nichts."""
    s = await run_in_threadpool(llm.settings)
    s.context = body.context or limit.SUGGESTED
    most = await limit.highest(s)
    if most and s.context > most:
        raise HTTPException(400, f"Das Modell {s.model} kann höchstens {most:,} Token.".replace(",", "."))
    word, line = secrets.token_hex(3), "Dieser Satz füllt nur den Platz und hat für die Aufgabe keine Bedeutung.\n"
    text = f"Das Kennwort lautet {word}.\n\n" + line * int(s.context * 2.6 / len(line)) + "\nWie lautet das Kennwort vom Anfang? Antworte nur mit dem Kennwort."
    start = time.monotonic()
    try:
        answer = await llm.ask("llm-check-limit", [{"role": "user", "content": text}], s)
    except LLM_ERRORS as exc:
        raise llm_failed(exc, s) from exc
    return {"context": s.context, "read": word in answer["text"].lower(), "seconds": round(time.monotonic() - start, 1), "applied": await limit.is_ollama(s), "gpu": (await limit.loaded(s)).get("gpu"), "model": s.model}

"""Was alle Endpunkte teilen: Formate, angemeldetes Konto, Fehler der KI."""
from typing import Annotated, Literal

import httpx
from fastapi import Cookie, Depends, HTTPException
from fastapi import Path as PathParam
from pydantic import StringConstraints

import auth
import llm

Id = Annotated[str, PathParam(pattern=r"^[0-9a-f]{32}$")]
Key = Annotated[str, PathParam(pattern=r"^[a-z0-9-]{1,80}$")]   # Buch, Zielgruppe oder Abschnitt
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=200)]
Animal = Literal[auth.ANIMALS]
LLM_ERRORS = (httpx.HTTPError, llm.ApiKeyError, llm.LLMAnswerError)


def signed_in(session: Annotated[str | None, Cookie(alias=auth.COOKIE)] = None) -> dict:
    account = auth.account_for(session)
    if not account:
        raise auth.AuthError("Bitte anmelden.")
    return account


def administrator(account: Annotated[dict, Depends(signed_in)]) -> dict:
    if not account["admin"]:
        raise HTTPException(403, "Das dürfen nur Administratoren.")
    return account


Account = Annotated[dict, Depends(signed_in)]
Admin = Annotated[dict, Depends(administrator)]


def llm_failed(exc: Exception, settings) -> HTTPException:
    return HTTPException(502, llm.error_text(exc, settings))

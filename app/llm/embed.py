"""Vektoren für den Vergleich nach Bedeutung, über /v1/embeddings (Ollama, vLLM, LM Studio).

Die Schreibhilfe läuft beim Tippen mit. Deshalb wartet sie nicht lange, und nach einem Fehler fragt sie einige Minuten nicht mehr.
"""
import math
import time

import httpx

import config
import tracing

from . import api_key
from .client import settings

TIMEOUT = httpx.Timeout(20, connect=3)
PAUSE = 300   # Sekunden nach einem Fehler
BATCH = 32

_paused: dict[str, float] = {}   # Modell -> Zeitpunkt, bis zu dem es nicht mehr gefragt wird


class EmbedError(Exception):
    """Das Embedding-Modell fehlt oder antwortet nicht."""


def embed_model() -> str:
    return config.LLM_EMBED_MODEL


def embed_ready(model: str = "") -> bool:
    model = model or config.LLM_EMBED_MODEL
    return bool(model) and time.monotonic() >= _paused.get(model, 0)


async def embed(texts: list[str], model: str = "") -> list[list[float]]:
    if not embed_ready(model):
        raise EmbedError
    s, result, model = settings(), [], model or config.LLM_EMBED_MODEL
    try:
        with tracing.observe("embed", as_type="embedding", model=model, input=tracing.content(texts), metadata={"texts": len(texts)}):
            async with httpx.AsyncClient(timeout=TIMEOUT, verify=s.verify_tls) as client:
                for start in range(0, len(texts), BATCH):
                    part = texts[start:start + BATCH]
                    resp = await client.post(f"{config.LLM_EMBED_BASE_URL}/embeddings", json={"model": model, "input": part},
                                             headers=api_key.headers(s.api_key))
                    resp.raise_for_status()
                    rows = sorted(resp.json()["data"], key=lambda r: r.get("index", 0))
                    vectors = [[float(v) for v in r["embedding"]] for r in rows]
                    if len(vectors) != len(part) or not all(v and all(map(math.isfinite, v)) for v in vectors):
                        raise ValueError
                    result += vectors
    except (httpx.HTTPError, api_key.ApiKeyError, ValueError, KeyError, TypeError, AttributeError) as exc:
        _paused[model] = time.monotonic() + PAUSE
        raise EmbedError from exc
    return result


async def embed_check() -> str:
    """ok, off (abgeschaltet), missing (Modell fehlt) oder error."""
    if not config.LLM_EMBED_MODEL:
        return "off"
    s = settings()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, verify=s.verify_tls) as client:
            resp = await client.post(f"{config.LLM_EMBED_BASE_URL}/embeddings", json={"model": config.LLM_EMBED_MODEL, "input": ["Test"]},
                                     headers=api_key.headers(s.api_key))
        if resp.status_code == 200 and resp.json()["data"][0]["embedding"]:
            _paused.pop(config.LLM_EMBED_MODEL, None)   # nach dem Laden des Modells gleich weiter, nicht erst nach der Pause
            return "ok"
        return "missing" if resp.status_code in (400, 404) else "error"
    except (httpx.HTTPError, api_key.ApiKeyError, ValueError, KeyError, IndexError, TypeError):
        return "error"

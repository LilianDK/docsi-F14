"""Reranker: ein kleines Modell, das Frage und Stelle zusammen liest und bewertet, wie gut die Stelle antwortet.

Zwei Arten von Servern: /v1/rerank wie bei llama.cpp, vLLM, Jina und Cohere, oder /rerank von Text Embeddings Inference. Ollama hat dafür keine Schnittstelle.
"""
import math

import httpx

import config
import tracing

from . import api_key
from .client import settings

TIMEOUT = httpx.Timeout(60, connect=3)
MAX_CHARS = 2000   # je Stelle, mehr lesen diese Modelle meist nicht


class RerankError(Exception):
    """Der Reranker fehlt oder antwortet nicht, die Meldung ist für die Oberfläche."""


def rerank_ready() -> bool:
    return bool(config.LLM_RERANK_BASE_URL)


async def rerank(question: str, texts: list[str], model: str = "") -> list[float]:
    """Eine Zahl je Text, höher passt besser."""
    if not rerank_ready():
        raise RerankError("Es ist kein Reranker eingestellt (LLM_RERANK_BASE_URL).")
    s, base, model = settings(), config.LLM_RERANK_BASE_URL, model or config.LLM_RERANK_MODEL
    texts = [t[:MAX_CHARS] for t in texts]
    try:
        with tracing.observe("rerank", as_type="span", input=tracing.content(question), metadata={"texts": len(texts), "model": model}):
            async with httpx.AsyncClient(timeout=TIMEOUT, verify=s.verify_tls) as client:
                found = await client.post(f"{base}/rerank", json={"model": model, "query": question, "documents": texts, "texts": texts}, headers=api_key.headers(s.api_key))
                found.raise_for_status()
                rows = found.json()
        rows = rows.get("results", rows.get("data")) if isinstance(rows, dict) else rows
        score = {r["index"]: float(r.get("relevance_score", r.get("score"))) for r in rows}
        if set(score) != set(range(len(texts))) or not all(map(math.isfinite, score.values())):
            raise ValueError
        return [score[i] for i in range(len(texts))]
    except httpx.HTTPStatusError as exc:
        raise RerankError(f"Der Reranker antwortet mit Fehler {exc.response.status_code}.") from exc
    except httpx.HTTPError as exc:
        raise RerankError("Der Reranker ist nicht erreichbar.") from exc
    except (api_key.ApiKeyError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise RerankError("Der Reranker antwortet in einem unbekannten Format.") from exc

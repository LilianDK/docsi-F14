"""Token-Grenze des Sprachmodells: Wie viel passt in eine Anfrage, samt Antwort?

Ein Administrator stellt sie in der App ein. Ollama bekommt den Wert mit jeder Anfrage (num_ctx), am Server ändert sich nichts. Bei anderen Servern ist er
nur die bekannte Grenze. In beiden Fällen teilt docsi Texte danach auf und meldet, was nicht passt, statt es still kürzen zu lassen.
"""
import json
import time

import httpx

import config
import database as db

from . import api_key

SUGGESTED = 16_384
LOWEST, HIGHEST = 2_048, 1_000_000
CHARS = 3             # Zeichen je Token, vorsichtig gerechnet: deutscher Text hat eher 3,5 bis 4
FIXED = 2_000         # Zeichen für die festen Anweisungen einer Anfrage
AGAIN = 300           # Sekunden, bis docsi einen Server ohne Ollama-Schnittstelle wieder fragt

_ollama: dict[str, float] = {}   # Adresse -> inf: ist Ollama, sonst Zeitpunkt der nächsten Frage


def load(c) -> int:
    """Eingestellte Grenze in Token, 0: wie am Server."""
    row = c.execute("SELECT value FROM app_settings WHERE name = 'llm'").fetchone()
    return json.loads(row["value"])["context"] if row else 0


def save(c, context: int) -> None:
    c.execute("INSERT OR REPLACE INTO app_settings (name, value) VALUES ('llm', ?)", (db.dumps({"context": context}),))


def root(s) -> str:
    return s.base_url.removesuffix("/v1")


async def _look(s, method: str, path: str, **more) -> dict:
    """Antwort der Ollama-Schnittstelle, leer bei jedem Fehler."""
    try:
        async with httpx.AsyncClient(timeout=5, verify=s.verify_tls) as client:
            found = await client.request(method, f"{root(s)}{path}", headers=api_key.headers(s.api_key), **more)
            found.raise_for_status()
            data = found.json()
            return data if isinstance(data, dict) else {}
    except (httpx.HTTPError, api_key.ApiKeyError, ValueError):
        return {}


async def is_ollama(s) -> bool:
    if _ollama.get(s.base_url, 0) <= time.monotonic():
        _ollama[s.base_url] = float("inf") if "version" in await _look(s, "GET", "/api/version") else time.monotonic() + AGAIN
    return _ollama[s.base_url] == float("inf")


async def loaded(s) -> dict:
    """{context, gpu} des geladenen Modells, gpu als Anteil von 0 bis 1. Leer, wenn es nicht geladen oder der Server kein Ollama ist."""
    if not await is_ollama(s):
        return {}
    for m in (await _look(s, "GET", "/api/ps")).get("models") or []:
        if m.get("name") in (s.model, f"{s.model}:latest") and m.get("context_length"):
            return {"context": m["context_length"], "gpu": round(m.get("size_vram", 0) / m["size"], 2) if m.get("size") else None}
    return {}


async def highest(s) -> int:
    """So viele Token kann das Modell höchstens, 0: unbekannt."""
    if not await is_ollama(s):
        return 0
    info = (await _look(s, "POST", "/api/show", json={"model": s.model})).get("model_info") or {}
    return next((v for k, v in info.items() if k.endswith(".context_length") and isinstance(v, int)), 0)


async def limit(s) -> int:
    """Die Grenze, die jetzt gilt: die eingestellte, sonst die des geladenen Modells, 0: unbekannt."""
    return s.context or (await loaded(s)).get("context", 0)


def chars(tokens: int) -> int:
    """So viele Zeichen Material passen in eine Anfrage. Ein Viertel der Grenze, höchstens 4.096 Token, bleibt für die Antwort."""
    return max(1_000, (tokens - min(tokens // 4, 4_096)) * CHARS - FIXED) if tokens else config.LLM_MAX_CHARS


async def room(s) -> int:
    return chars(await limit(s))

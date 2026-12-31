"""Gespräch mit dem KI-Server über die OpenAI-kompatible Chat-Completions-API.

Ist eine Token-Grenze eingestellt und der Server ein Ollama, geht die Anfrage an dessen eigene Schnittstelle /api/chat. Nur dort lässt sie sich mitschicken.
"""
import re
from dataclasses import dataclass

import httpx

import config
import database as db
import tracing

from . import api_key, limit

CERTIFICATE_HINT = ("Das Zertifikat des KI-Servers wird nicht anerkannt. Bei selbstsignierten Zertifikaten im eigenen Netz "
                    "LLM_VERIFY_TLS=false setzen (im Chart llm.verifyTls)")


@dataclass
class LLMSettings:
    """Verbindung zur KI aus der .env bzw. den Umgebungsvariablen (im Cluster: ConfigMap/Secret). Nur die Token-Grenze steht in der App."""
    base_url: str  # Adresse des Sprachmodells
    model: str  # Name des Modells
    api_key: str = ""  # Schlüssel für den Zugang, leer = ohne
    verify_tls: bool = True  # Zertifikat des Servers prüfen
    context: int = 0   # Token je Anfrage samt Antwort, 0: wie am Server eingestellt


def settings() -> LLMSettings:
    with db.read() as c:
        context = limit.load(c)
    return LLMSettings(config.LLM_BASE_URL, config.LLM_MODEL, config.LLM_API_KEY, config.LLM_VERIFY_TLS, context)


class LLMAnswerError(Exception):
    """Der KI-Server hat geantwortet, aber ohne brauchbaren Text."""


async def models(s) -> list[str]:
    """Namen aller Modelle auf dem KI-Server, leer bei einem Fehler."""
    try:
        async with httpx.AsyncClient(timeout=5, verify=s.verify_tls) as client:
            found = await client.get(f"{s.base_url}/models", headers=api_key.headers(s.api_key))
            found.raise_for_status()
            return sorted(m["id"] for m in found.json()["data"])
    except (httpx.HTTPError, api_key.ApiKeyError, ValueError, KeyError, TypeError):
        return []


async def ask(name: str, messages: list[dict], s, **metadata) -> dict:
    """Eine Anfrage an die KI. name und metadata erscheinen im Tracing. s: LLMSettings. Was sicher nicht in die Grenze passt, geht gar nicht erst hinaus."""
    most, length = await limit.limit(s), sum(len(m["content"]) for m in messages)
    if most and length / 4 > most:
        raise LLMAnswerError(_too_long(most, length))
    direct = bool(s.context) and await limit.is_ollama(s)
    url, payload = (f"{limit.root(s)}/api/chat", _for_ollama(messages, s)) if direct else (f"{s.base_url}/chat/completions", _for_openai(messages, s))
    with tracing.observe(name, as_type="generation", model=s.model,
                         model_parameters={"temperature": config.LLM_TEMPERATURE, **({"context": s.context} if s.context else {})}, input=tracing.content(messages),
                         metadata=metadata) as gen:
        async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT, verify=s.verify_tls) as client:
            resp = await client.post(url, json=payload, headers=api_key.headers(s.api_key))
            if _refused_length(resp):
                raise LLMAnswerError(_too_long(most, length))
            if resp.status_code in (400, 422) and payload.pop("think" if direct else "reasoning_effort", None) is not None:   # nicht jeder Server und nicht jedes Modell kennt das Feld
                resp = await client.post(url, json=payload, headers=api_key.headers(s.api_key))
        resp.raise_for_status()
        try:
            data = resp.json()
            text, stopped, usage = _read_ollama(data) if direct else _read_openai(data)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise LLMAnswerError("Die Antwort des KI-Servers hat ein unbekanntes Format.") from None
        gen.update(output=tracing.content(text), usage_details=usage)
    if not text and stopped == "length":
        raise LLMAnswerError(f"Der Platz für die Antwort hat nicht gereicht. {_WHERE}")
    if not text:
        raise LLMAnswerError("Die KI hat keinen Text geliefert.")
    return {"text": text, "model": s.model, "cut_off": stopped == "length"}


_WHERE = "Die Token-Grenze stellt ein Administrator unter „Projekte“ bei „KI und Suche einstellen“ ein."


def _too_long(most: int, length: int) -> str:
    size, known = f"{length // limit.CHARS:,}".replace(",", "."), f", die Grenze liegt bei {most:,}".replace(",", ".") if most else ""
    return f"Der Text ist zu lang für die KI: rund {size} Token{known}. Es wurde nichts gekürzt und nichts geschickt. {_WHERE}" if most and length / 4 > most else \
        f"Der Text ist zu lang für die KI, der Server hat ihn abgelehnt: rund {size} Token{known}. {_WHERE}"


def _refused_length(resp: httpx.Response) -> bool:
    """Lehnt der Server die Anfrage ab, weil sie nicht in das Kontextfenster passt? (Ollama und vLLM formulieren das verschieden)"""
    return resp.status_code in (400, 413, 422, 500) and bool(re.search(r"context (length|size|window)|prompt (is )?too long|input length", resp.text[:2000], re.I))


def _for_openai(messages: list[dict], s) -> dict:
    return {"model": s.model, "messages": messages, "temperature": config.LLM_TEMPERATURE, **({"reasoning_effort": config.LLM_REASONING_EFFORT} if config.LLM_REASONING_EFFORT else {})}


def _for_ollama(messages: list[dict], s) -> dict:
    """truncate und shift: Ollama soll ablehnen, was nicht passt, statt still den Anfang wegzulassen. Ältere Fassungen übergehen die Felder."""
    think = {"none": False, "low": "low", "medium": "medium", "high": "high"}.get(config.LLM_REASONING_EFFORT)
    return {"model": s.model, "messages": messages, "stream": False, "truncate": False, "shift": False,
            "options": {"num_ctx": s.context, "temperature": config.LLM_TEMPERATURE}, **({} if think is None else {"think": think})}


def _read_openai(data: dict) -> tuple[str, str | None, dict | None]:
    choice, usage = data["choices"][0], data.get("usage") or {}
    return _clean(choice["message"].get("content") or ""), choice.get("finish_reason"), _usage(usage.get("prompt_tokens"), usage.get("completion_tokens"), usage.get("total_tokens"))


def _read_ollama(data: dict) -> tuple[str, str | None, dict | None]:
    return _clean(data["message"].get("content") or ""), data.get("done_reason"), _usage(data.get("prompt_eval_count"), data.get("eval_count"))


def _clean(text: str) -> str:
    """Denkschritte mancher Modelle und einen Codeblock um die ganze Antwort entfernen."""
    text = re.sub(r"^\s*<think>.*?</think>", "", text, flags=re.S).strip()
    wrapped = re.fullmatch(r"```(?:markdown|md)\s*\n(.*)\n```", text, flags=re.S)
    return wrapped[1].strip() if wrapped else text


def _usage(asked, answered, total=None) -> dict | None:
    return {k: v for k, v in {"input": asked, "output": answered, "total": total}.items() if isinstance(v, int)} or None


def _is_certificate_error(exc: Exception) -> bool:
    return "CERTIFICATE_VERIFY_FAILED" in str(exc)


async def check(s) -> dict:
    """Prüft, ob der KI-Server erreichbar ist und das eingestellte Modell kennt."""
    result = {"llm_model": s.model}
    try:
        async with httpx.AsyncClient(timeout=5, verify=s.verify_tls) as client:
            r = await client.get(f"{s.base_url}/models", headers=api_key.headers(s.api_key))
    except api_key.ApiKeyError as exc:
        return {**result, "llm": f"nicht nutzbar ({exc})"}
    except httpx.HTTPError as exc:
        reason = CERTIFICATE_HINT if _is_certificate_error(exc) else exc.__class__.__name__
        return {**result, "llm": f"nicht erreichbar ({reason})"}
    if r.status_code in (401, 403):
        return {**result, "llm": f"lehnt den Zugriff ab ({r.status_code}). {api_key.describe(s.api_key)}".rstrip(".")}
    if r.status_code != 200:
        return {**result, "llm": f"Fehler {r.status_code}"}
    try:
        models = [m.get("id") for m in r.json().get("data") or [] if m.get("id")]
    except (ValueError, AttributeError):
        return {**result, "llm": "Antwort ist keine OpenAI-kompatible Modellliste"}
    wanted = {s.model, f"{s.model}:latest"}  # Ollama: "gemma4" entspricht "gemma4:latest"
    return {**result, "llm": "ok" if not models or wanted & set(models) else "model_missing", "llm_models": models}


def error_text(exc: Exception, s) -> str:
    """KI-Fehler in einen lesbaren Satz übersetzen."""
    if isinstance(exc, httpx.HTTPStatusError):
        try:  # OpenAI-/Ollama-Fehlerformat
            detail = exc.response.json().get("error", {})
            detail = detail.get("message") if isinstance(detail, dict) else detail
        except (ValueError, AttributeError):
            detail = None
        text = api_key.redact(str(detail or exc.response.text[:300]), s.api_key)
        if exc.response.status_code in (401, 403):
            return f"KI-Fehler {exc.response.status_code}: {text.rstrip('.')}. {api_key.describe(s.api_key)}"
        return f"KI-Fehler {exc.response.status_code}: {text}"
    if isinstance(exc, httpx.HTTPError):
        return f"KI nicht erreichbar: {CERTIFICATE_HINT if _is_certificate_error(exc) else exc or exc.__class__.__name__}"
    return f"KI-Fehler: {exc}"

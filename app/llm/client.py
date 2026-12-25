"""Gespräch mit dem KI-Server über die OpenAI-kompatible Chat-Completions-API."""
import re
from dataclasses import dataclass

import httpx

import config
import tracing

from . import api_key

CERTIFICATE_HINT = ("Das Zertifikat des KI-Servers wird nicht anerkannt. Bei selbstsignierten Zertifikaten im eigenen Netz "
                    "LLM_VERIFY_TLS=false setzen (im Chart llm.verifyTls)")


@dataclass
class LLMSettings:
    """Verbindung zur KI, ausschließlich aus der .env bzw. den Umgebungsvariablen (im Cluster: ConfigMap/Secret)."""
    base_url: str
    model: str
    api_key: str = ""
    verify_tls: bool = True


def settings() -> LLMSettings:
    return LLMSettings(config.LLM_BASE_URL, config.LLM_MODEL, config.LLM_API_KEY, config.LLM_VERIFY_TLS)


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
    """Eine Anfrage an die KI. name und metadata erscheinen im Tracing. s: LLMSettings."""
    payload = {"model": s.model, "messages": messages, "temperature": config.LLM_TEMPERATURE}
    if config.LLM_REASONING_EFFORT:
        payload["reasoning_effort"] = config.LLM_REASONING_EFFORT
    with tracing.observe(name, as_type="generation", model=s.model,
                         model_parameters={"temperature": config.LLM_TEMPERATURE}, input=tracing.content(messages),
                         metadata=metadata) as gen:
        async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT, verify=s.verify_tls) as client:
            resp = await client.post(f"{s.base_url}/chat/completions", json=payload, headers=api_key.headers(s.api_key))
            if resp.status_code in (400, 422) and payload.pop("reasoning_effort", None):   # nicht jeder Server kennt das Feld
                resp = await client.post(f"{s.base_url}/chat/completions", json=payload, headers=api_key.headers(s.api_key))
        resp.raise_for_status()
        try:
            data = resp.json()
            choice = data["choices"][0]
            text = _clean(choice["message"].get("content") or "")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise LLMAnswerError("Die Antwort des KI-Servers hat ein unbekanntes Format.") from None
        gen.update(output=tracing.content(text), usage_details=_usage(data.get("usage") or {}))
    if not text and choice.get("finish_reason") == "length":
        raise LLMAnswerError("Der Platz für die Antwort hat nicht gereicht. Der Kontext des Modells ist am KI-Server zu klein eingestellt.")
    if not text:
        raise LLMAnswerError("Die KI hat keinen Text geliefert.")
    return {"text": text, "model": s.model, "cut_off": choice.get("finish_reason") == "length"}


def _clean(text: str) -> str:
    """Denkschritte mancher Modelle und einen Codeblock um die ganze Antwort entfernen."""
    text = re.sub(r"^\s*<think>.*?</think>", "", text, flags=re.S).strip()
    wrapped = re.fullmatch(r"```(?:markdown|md)\s*\n(.*)\n```", text, flags=re.S)
    return wrapped[1].strip() if wrapped else text


def _usage(usage: dict) -> dict | None:
    pairs = {"input": usage.get("prompt_tokens"), "output": usage.get("completion_tokens"), "total": usage.get("total_tokens")}
    return {k: v for k, v in pairs.items() if isinstance(v, int)} or None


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

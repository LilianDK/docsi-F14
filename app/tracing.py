"""Optionales Langfuse-Tracing. Ohne Keys ist alles ein No-Op, die App läuft unverändert.

Erfasst wird jeder Aufruf an die KI: Buch fragen, Entwürfe, Umformulieren, Prüfen von Hinweisen und die Vektoren der Schreibhilfe,
mit Dauer, Modell, Tokens und Fehlern. Texte und Fehlertexte gehen nur mit, wenn LANGFUSE_LOG_CONTENT=true ist. Namen von Konten nie.
"""
import logging
from contextlib import contextmanager

import config

log = logging.getLogger("docsi.tracing")
_client = None

if config.TRACING_ENABLED:
    try:
        from langfuse import Langfuse

        _client = Langfuse(
            public_key=config.LANGFUSE_PUBLIC_KEY,
            secret_key=config.LANGFUSE_SECRET_KEY,
            base_url=config.LANGFUSE_BASE_URL,
            environment=config.LANGFUSE_ENVIRONMENT,
            release=config.VERSION,
        )
    except Exception as exc:  # Tracing darf die App nie blockieren
        log.warning("Langfuse konnte nicht initialisiert werden: %s", exc)
        _client = None


def enabled() -> bool:
    return _client is not None


def content(value):
    """Inhalte nur übertragen, wenn LANGFUSE_LOG_CONTENT=true."""
    return value if config.LANGFUSE_LOG_CONTENT else "[ausgeblendet]"


def _kind(exc: BaseException) -> str:
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return f"{type(exc).__name__} {status}" if status else type(exc).__name__


class _NoOp:
    def update(self, **_):
        return self


@contextmanager
def observe(name: str, as_type: str = "span", **kwargs):
    if _client is None:
        yield _NoOp()
        return
    try:
        cm = _client.start_as_current_observation(name=name, as_type=as_type, **kwargs)
        obs = cm.__enter__()
    except Exception as exc:
        log.warning("Langfuse-Span '%s' fehlgeschlagen: %s", name, exc)
        yield _NoOp()
        return
    try:
        yield obs
    except BaseException as exc:
        # Nur die Art des Fehlers: Seine Meldung kann Text aus der Anfrage enthalten. Deshalb endet der Span auch ohne die Ausnahme
        try:
            obs.update(level="ERROR", status_message=str(exc)[:500] if config.LANGFUSE_LOG_CONTENT else _kind(exc))
        finally:
            cm.__exit__(None, None, None)
        raise
    else:
        cm.__exit__(None, None, None)


def flush():
    if _client is not None:
        try:
            _client.flush()
        except Exception as exc:
            log.warning("Langfuse-Flush fehlgeschlagen: %s", exc)

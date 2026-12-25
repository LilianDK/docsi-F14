"""Ausprobieren auf dem eigenen Rechner: ohne Anmeldung, aber nur über localhost.

Eingeschaltet wird das mit LOCAL_ACCOUNT. Die Rechte prüft der Server wie sonst auch, es entfällt nur das Passwort.
Im Netz gilt das nicht. Deshalb startet die App so nicht auf einer anderen Adresse, und jeder Aufruf wird geprüft.
Nur OPEN_ACCESS hebt beides auf, für ein abgeschottetes Netz: Dann darf jeder, der die Adresse erreicht, alles.
"""
import os
import sys

from fastapi import Request

import config

LOOPBACK = ("127.0.0.1", "::1", "localhost")


def refuse_network(args: list[str] | None = None) -> None:
    """Beim Start: Abbruch, wenn die App auf einer Adresse lauschen soll, die andere erreichen."""
    if not config.LOCAL_ACCOUNT or config.OPEN_ACCESS:
        return
    args = sys.argv if args is None else args
    hosts = [os.environ["UVICORN_HOST"]] if os.getenv("UVICORN_HOST") else []
    hosts += [args[i + 1] for i, a in enumerate(args[:-1]) if a == "--host"] + [a.split("=", 1)[1] for a in args if a.startswith("--host=")]
    if any(h not in LOOPBACK for h in hosts):
        raise SystemExit("LOCAL_ACCOUNT schaltet die Anmeldung ab und geht nur mit --host 127.0.0.1. Für den Betrieb im Netz bitte leer lassen.")


def allowed(request: Request) -> bool:
    """Kommt der Aufruf von diesem Rechner, unter dem Namen localhost, ohne Umweg und nicht von einer fremden Webseite?"""
    if config.OPEN_ACCESS:
        return True
    host = request.headers.get("host", "")
    name = host.rsplit(":", 1)[0].strip("[]") if not host.endswith("]") else host.strip("[]")
    origin = request.headers.get("origin")
    return (request.client is not None and request.client.host in LOOPBACK and name in LOOPBACK
            and not any(h in request.headers for h in ("forwarded", "x-forwarded-for", "x-forwarded-host", "x-real-ip"))
            and (origin is None or origin == f"http://{host}"
                 or origin == "null" and request.method == "GET" and request.url.path.startswith("/vendor/drawio/")))   # der Rahmen von draw.io

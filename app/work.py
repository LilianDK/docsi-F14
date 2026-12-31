"""Arbeit im Hintergrund: Bücher weiter befüllen und übersetzen, Kommentare übersetzen und geänderte Abschnitte mit den anderen Büchern vergleichen.

Was zu tun ist, steht in der Datenbank. Deshalb geht nach einem Neustart nichts verloren.
"""
import asyncio
import logging

import both_ways
import database as db
import fill
import tasks
import translate

EVERY = 30   # Sekunden


def _filling() -> list[str]:
    with db.read() as c:
        return [r["project"] for r in c.execute("SELECT DISTINCT f.project FROM fills f JOIN projects p ON p.id = f.project WHERE f.status = 'waiting' AND p.removed IS NULL")]


async def loop() -> None:
    while True:
        try:
            for project in await asyncio.to_thread(_filling):
                fill.later(project)
            for project in await asyncio.to_thread(translate.waiting):
                translate.later(project)
            both_ways.comments_later()
            await tasks.look()
        except Exception:   # zum Beispiel eine gesperrte Datenbank: Gleich kommt der nächste Versuch
            logging.getLogger("docsi").exception("Arbeit im Hintergrund unterbrochen")
        await asyncio.sleep(EVERY)

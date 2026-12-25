"""Misst, wie gut docsi-F14 zu Aussagen aus Besprechungen die richtigen Stellen findet, an app/tests/conflict_examples.json.

    python tools/treffer.py          nur Wörter vergleichen, ohne KI
    python tools/treffer.py --ki     mit dem Sprachmodell und dem Embedding-Modell aus LLM_BASE_URL, LLM_MODEL und LLM_EMBED_MODEL
Die Texte stammen aus tools/beispiel und sind erfunden. Gespeichert wird nichts.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
WITH_AI = "--ki" in sys.argv
if not WITH_AI:
    os.environ["LLM_EMBED_MODEL"] = ""

import beispiel   # noqa: E402
import book_template   # noqa: E402
import conflicts   # noqa: E402
import tables   # noqa: E402


def spots() -> list[dict]:
    """Alle Stellen der drei Bücher, jede mit ihrem Buch."""
    found = []
    core = book_template.core()
    users = [book_template.user_book({"id": i, "name": n, "description": d, "position": p}) for p, (i, n, d) in enumerate(book_template.FIRST_AUDIENCES)]
    for book in [core, *users]:
        saved = beispiel.read(f"{book['id']}.md", "0")

        def fill(t: dict) -> dict:
            own = saved.get(t["id"], {"text": "", "tables": []})
            return {"id": t["id"], "title": t["title"], "text": own["text"], "tables": tables.norm_all(own["tables"]),
                    "sections": [fill(s) for s in t.get("sections", [])]}
        found += [{**s, "book": book["id"]} for s in conflicts.passages({"chapters": [fill(c) for c in book["chapters"]]})]
    return found


async def look(example: dict, every: list[dict]) -> list[dict]:
    """Treffer der App zu einem Beispiel. Mit KI urteilt das große Modell je Buch, sonst zählt der Vergleich der Wörter."""
    near = await conflicts.candidates(example, every)
    if not WITH_AI:
        return [s for s in near if s["clear"]]
    found = []
    for book in dict.fromkeys(s["book"] for s in near):
        found += await conflicts.judge(example, [s for s in near if s["book"] == book])
    return found


async def measure(examples: list[dict], every: list[dict], talk: bool = True) -> dict:
    hits = right = quiet = kinds = 0
    real = [e for e in examples if e["spots"]]
    for e in examples:
        found = await look(e, every)
        topics = list(dict.fromkeys(s["topic"] for s in found))
        good = any(t in e["spots"] for t in topics) if e["spots"] else not topics
        hits += bool(e["spots"]) and good
        quiet += not e["spots"] and good
        right += bool(e["spots"]) and bool(topics) and topics[0] in e["spots"]
        kinds += bool(e["spots"]) and any(s.get("verdict") == e["verdict"] and s["topic"] in e["spots"] for s in found)
        if talk:
            print(f"{'ok  ' if good else 'FEHL'} {e['verdict']:9}{e['quote'][:62]:64}{', '.join(topics) or 'nichts'}")
    return {"gefunden": (hits, len(real)), "an erster Stelle": (right, len(real)), "zu Recht nichts": (quiet, len(examples) - len(real)),
            **({"richtig eingeordnet": (kinds, len(real))} if WITH_AI else {})}


async def main() -> None:
    every = spots()
    examples = json.loads((ROOT / "app/tests/conflict_examples.json").read_text(encoding="utf-8"))["examples"]
    print(f"{len(every)} Stellen in drei Büchern, {'mit KI' if WITH_AI else 'nur Wörter'}\n")
    for title, part in (("Zum Einstellen benutzt", [e for e in examples if e.get("tune")]), ("Zum Prüfen", [e for e in examples if not e.get("tune")])):
        print(f"\n{title}")
        for name, (n, of) in (await measure(part, every)).items():
            print(f"  {name}: {n} von {of}")


if __name__ == "__main__":
    asyncio.run(main())

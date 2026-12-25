"""Misst, ob „Buch fragen“ zu den Fragen aus tools/beispiel/fragen.json die richtigen Stellen findet, mit und ohne Begriffsmodell.

    python tools/fragen.py           nur Wörter und Begriffsmodell, ohne KI
    python tools/fragen.py --ki      dazu Bedeutung und Reranker, mit den Servern aus LLM_BASE_URL, LLM_EMBED_MODEL und LLM_RERANK_BASE_URL
    python tools/fragen.py --alle    zeigt auch jede Frage einzeln
Das Buch und die Begriffe stammen aus tools/beispiel, alle Begriffe gelten hier als bestätigt. Gearbeitet wird in einem Ordner, der danach verschwindet.
"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
WITH_AI = "--ki" in sys.argv

import beispiel   # noqa: E402
import book_template   # noqa: E402
import concepts   # noqa: E402
import config   # noqa: E402
import database as db   # noqa: E402
import rag   # noqa: E402
import tables   # noqa: E402

KEEP = (1, 3, 8)   # Trifft es die erste Stelle, eine der ersten drei, eine der acht, die an die KI gehen?


def book() -> dict:
    core, saved = book_template.core(), beispiel.read("kern.md", "0")

    def fill(t: dict) -> dict:
        own = saved.get(t["id"], {"text": "", "tables": []})
        return {"id": t["id"], "title": t["title"], "text": own["text"], "tables": tables.norm_all(own["tables"]), "sections": [fill(s) for s in t.get("sections", [])]}
    return {"title": core["title"], "chapters": [fill(c) for c in core["chapters"]]}


def graph() -> dict:
    file = concepts.parse((ROOT / "tools/beispiel/begriffe.json").read_bytes())
    return {"concepts": {e.id: e.model_dump() for e in file.concept}, "links": [{**x.model_dump(), "planned": x.status == "geplant"} for x in file.link], "verbs": {v.id: v.model_dump() for v in file.verb}}


async def measure(name: str, spots: list[dict], known: dict, questions: list[dict], settings: rag.Settings) -> None:
    hits, missed, ms = dict.fromkeys(KEEP, 0), [], 0
    for q in questions:
        found = await rag.search("probe", spots, known, q["frage"], settings)
        ms += sum(s["ms"] for s in found["steps"])
        places = [n for n, i in enumerate(found["found"], 1) if spots[i]["topic"] in q["abschnitte"]]
        for k in KEEP:
            hits[k] += bool(places) and places[0] <= k
        if not places or "--alle" in sys.argv:
            missed.append(f"      {places[0] if places else 'fehlt':>5}  {q['frage']}")
    print(f"{name:44}" + "".join(f"{hits[k]:>8}" for k in KEEP) + f"{ms / len(questions):>9.0f} ms")
    print("\n".join(missed), end="\n" if missed else "")


async def main() -> None:
    questions = json.loads((ROOT / "tools/beispiel/fragen.json").read_text(encoding="utf-8"))["fragen"]
    spots, known = rag.chunks(book(), rag.Settings().size, False), graph()
    print(f"{len(questions)} Fragen, {len(spots)} Stellen. Richtige Stelle unter den ersten …\n{'':44}" + "".join(f"{k:>8}" for k in KEEP))
    ways = [("Wörter", {"meaning": False, "graph": False}), ("Wörter und Begriffsmodell, 0 Schritte", {"meaning": False, "hops": 0}), ("Wörter und Begriffsmodell, 1 Schritt", {"meaning": False}),
            ("Wörter und Begriffsmodell, 2 Schritte", {"meaning": False, "hops": 2})]
    if WITH_AI:
        ways += [("Bedeutung", {"words": False, "graph": False}), ("Wörter und Bedeutung", {"graph": False}), ("Alle drei, 0 Schritte", {"hops": 0}), ("Alle drei, 1 Schritt", {}),
                 ("Wörter und Bedeutung, dann Reranker", {"graph": False, "rerank": "server"}), ("Alle drei, dann Reranker", {"rerank": "server"}), ("Alle drei, Antwortmodell ordnet", {"rerank": "model"})]
    for name, change in ways:
        if change.get("rerank") == "server" and not config.LLM_RERANK_BASE_URL:
            print(f"{name:44}  kein Reranker eingestellt")
            continue
        await measure(name, spots, known, questions, rag.Settings(**{"rerank": "off", **change}))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        config.DATA_DIR = folder
        with db.write() as con:
            con.execute("INSERT INTO projects (id, name, created, inventory) VALUES ('probe', 'Probe', ?, '{}')", (db.now(),))
        asyncio.run(main())

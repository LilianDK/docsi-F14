"""Neue Begriffe: Wächst die Dokumentation, fragt docsi im Eingang, ob ein Wort ins Begriffsmodell soll.

Nach jedem Speichern im Hintergrund: Wörter sammeln, die öfter vorkommen und die weder Begriffsmodell noch Wortliste kennen. Die KI siebt Alltagswörter aus
und schlägt Erklärung, Art oder ein Synonym vor. Ohne KI bleiben nur auffällige Wörter wie „Delta-Sheet“ oder „LLM_MODEL“. Aufnehmen tut immer eine Person.
Ein ignoriertes oder ausgesiebtes Wort kommt nicht wieder.
"""
import asyncio
import json
import logging
import re
from collections import Counter, defaultdict
from functools import lru_cache

import abbreviations
import book_template
import books
import concepts
import database as db
import languages
import links
import llm
import vectors
from api.common import LLM_ERRORS

CORE = book_template.CORE_ID
MOST = 30        # Wörter je Anfrage an die KI
ROUND = 2        # erhöhen, wenn sich die Frage an die KI ändert: Dann beurteilt sie offene Vorschläge neu
SPECIAL = re.compile(r"(?<![\w/.-])(?:[A-ZÄÖÜ]\w*(?:-[A-ZÄÖÜ0-9]\w*)+|[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+|[A-ZÄÖÜ][a-zäöüß]+(?:[A-Z][a-z]+)+|[A-Z]{2,}[A-Z0-9]*)(?![\w/]|\.\w|-\w)")
NOUN = re.compile(r"(?<=[a-zäöüß0-9,;“)] )[A-ZÄÖÜ][a-zäöüß]{4,}(?![\w/-]|\.\w)")   # mitten im Satz groß geschrieben
UMLAUTS = str.maketrans("äöü", "aou")
_log = logging.getLogger("docsi.new_terms")


def stem(word: str) -> str:
    """„Releases“ und „Release“ sind dasselbe Wort, „Stände“ und „Stand“ auch."""
    low = word.lower()
    return low if "_" in low or len(low) < 5 else re.sub(r"(?:ern|en|er|es|e|(?<=el)n|s)$", "", low.translate(UMLAUTS))


@lru_cache(2000)
def _words(text: str) -> tuple[tuple[str, bool], ...]:
    special = [m[0] for m in SPECIAL.finditer(text)]
    return tuple([(w, True) for w in special] + [(m[0], False) for m in NOUN.finditer(text)])


def _prose(book: dict) -> dict[str, str]:
    """Abschnitt -> Text, wie man ihn liest. Überschriften gibt die Vorlage vor, sie zählen nicht."""
    return {t["id"]: abbreviations.visible({"chapters": [{**t, "title": "", "sections": []}]}) for t in links.flat(book)}


def collect(prose: dict[str, dict[str, str]]) -> list[dict]:
    """[{key, word, special, book, says}], häufigste zuerst. prose: Buch -> Abschnitt -> Text."""
    forms: dict[str, Counter] = defaultdict(Counter)
    where: dict[str, set] = defaultdict(set)
    special = set()
    for book, topics in prose.items():
        for topic, text in topics.items():
            for word, odd in _words(text):
                key = stem(word)
                forms[key][word] += 1
                where[key].add((book, topic))
                special |= {key} if odd else set()
    found = []
    for key, seen in forms.items():
        count = seen.total()
        if count < (2 if key in special else 3) or key not in special and len(where[key]) < 2:
            continue
        word = min(seen, key=lambda w: (len(w), -seen[w], w))   # die Grundform ist die kürzeste
        book = CORE if any(b == CORE for b, _ in where[key]) else min(b for b, _ in where[key])
        texts = [prose[book][t] for t in prose[book] if (book, t) in where[key]]
        lines = [re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", s.strip())[:240] for t in texts for s in re.split(r"(?<=[.!?])\s+|\n", t) if any(w in s for w in seen)]
        # Ganze Sätze erklären mehr als Tabellenzellen und Stichpunkte
        lines = sorted(dict.fromkeys(lines), key=lambda s: not (s.endswith((".", "!", "?")) and s.count(" ") > 3))
        found.append({"key": key, "word": word, "special": key in special, "book": book, "says": lines[0] if lines else "", "lines": lines[:3], "count": count})
    return sorted(found, key=lambda f: (-f["count"], f["key"]))


def _known(c, project: str) -> dict[str, dict]:
    """Begriffe, auch unbestätigte, und Wortliste. Als bekannt gilt auch, was man nicht schreiben soll."""
    entries = {k: {"texts": {code: {**t, "also": [*t["also"], *t["avoid"]]} for code, t in e["texts"].items()}} for k, e in concepts.entries(c, project)["concept"].items()}
    for key, t in books.terms(c, project).items():
        entries["wort:" + key] = {"texts": {languages.MAIN: {"name": t["word"], "short": t["short"], "also": t["avoid"]}}}
    return entries


def _fresh(c, project: str) -> list[dict]:
    known = _known(c, project)
    names = {stem(w) for e in known.values() for w in concepts.words(e)}
    rows = [(stem(r["word"]), r["status"], r["judged"] and json.loads(r["data"]).get("round") == ROUND) for r in c.execute("SELECT word, status, judged, data FROM term_hints WHERE project = ?", (project,))]
    again = {key for key, status, judged in rows if status == "open" and not judged}   # auch wenn eine andere Form desselben Worts schon ausgesiebt ist
    decided = {key for key, status, judged in rows if status in ("taken", "ignored") or key not in again}
    prose = {b: _prose(books.working(c, project, b)) for b in books.templates(c, project)}
    found = [f for f in collect(prose) if f["key"] not in decided and f["key"] not in names]
    return [f for f in found if not concepts.used(known, f["word"])]


async def look(project: str) -> None:
    """Ein Durchgang im Hintergrund. Wirft nichts, was andere Aufgaben aufhält."""
    def gather():
        with db.read() as c:
            if not c.execute("SELECT 1 FROM projects WHERE id = ? AND removed IS NULL", (project,)).fetchone():
                return [], {}
            return _fresh(c, project)[:MOST], concepts.entries(c, project)
    found, model = await asyncio.to_thread(gather)
    if not found:
        return
    judged = await _judge(found, model)

    def store():
        with db.write() as c:
            if not c.execute("SELECT 1 FROM projects WHERE id = ?", (project,)).fetchone():
                return
            old = [(r["id"], r["key"], stem(r["word"])) for r in c.execute("SELECT id, key, word FROM term_hints WHERE project = ? AND status IN ('open', 'noise')", (project,))]
            for f in found:
                says = judged.get(f["key"]) if judged is not None else None
                if judged is None and not f["special"]:
                    continue   # ohne KI lässt sich ein Alltagswort nicht erkennen, beim nächsten Mal wieder
                c.executemany("DELETE FROM term_hints WHERE id = ?", [(i,) for i, key, now in old if now == f["key"] != key])   # früher nach anderer Regel gebildet
                status = "open" if judged is None or says else "noise"
                c.execute("INSERT INTO term_hints (id, project, key, word, book, status, judged, data, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (project, key) DO UPDATE SET "
                          "word = excluded.word, book = excluded.book, status = excluded.status, judged = excluded.judged, data = excluded.data WHERE status IN ('open', 'noise')",
                          (db.new_id(), project, f["key"], f["word"], f["book"], status, int(judged is not None), db.dumps({"says": f["says"], "round": ROUND, **(says or {})}), db.now()))
    await asyncio.to_thread(store)


vectors.also.append(look)


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


async def _judge(found: list[dict], model: dict) -> dict[str, dict] | None:
    """key -> {kind, note, same} für Fachbegriffe, der Rest fehlt. None: Die KI hat nicht brauchbar geantwortet."""
    names = {e["texts"][languages.MAIN]["name"]: k for k, e in model["concept"].items()}
    kinds = {k: e["texts"][languages.MAIN]["name"] for k, e in model["kind"].items()}
    try:
        answer = await llm.ask("llm-new-terms", llm.term_messages(found, list(names)[:300], kinds), llm.settings())
        rows = json.JSONDecoder().raw_decode(answer["text"][answer["text"].index("{"):])[0]["begriffe"]
        by = {f["word"].lower(): f["key"] for f in found}
        lines = {f["key"]: _plain(" ".join(f["lines"])) for f in found}
        def note(key: str, text: str) -> str:
            return "" if _plain(text) in lines[key] else text[:600]   # abgeschrieben ist nicht erklärt
        return {by[r["wort"].lower()]: {"kind": r.get("art") if r.get("art") in kinds else "", "note": note(by[r["wort"].lower()], str(r.get("erklaerung") or "")), "same": names.get(r.get("synonym_von"), "")}
                for r in rows if isinstance(r, dict) and str(r.get("wort", "")).lower() in by}
    except LLM_ERRORS:
        return None
    except (ValueError, KeyError, TypeError, AttributeError):
        _log.warning("Die KI hat zu neuen Begriffen nicht im erwarteten Format geantwortet")
        return None


# ---------- Eingang ----------
def _open(c, account: dict, project: str) -> dict[str, int]:
    books.project_row(c, project)
    books.require(c, account, project, CORE, books.EDIT)
    return books.levels(c, account, project)


def read(c, account: dict, project: str) -> dict:
    """{terms, kinds, concepts}. Ein Wort erscheint nur, wenn das Konto das Buch lesen darf, aus dem der Vorschlag stammt, und es dort noch steht."""
    levels = _open(c, account, project)
    rows = [r for r in c.execute("SELECT * FROM term_hints WHERE project = ? AND status = 'open' ORDER BY word COLLATE NOCASE", (project,)) if levels.get(r["book"], 0) >= books.COMMENT]
    model = concepts.entries(c, project)
    result = {"terms": [], "kinds": [{"id": k, "name": e["texts"][languages.MAIN]["name"]} for k, e in model["kind"].items()],
              "concepts": sorted(({"id": k, "name": e["texts"][languages.MAIN]["name"]} for k, e in model["concept"].items()), key=lambda e: e["name"].lower())}
    if not rows:
        return result
    places: dict[str, list] = defaultdict(list)
    for book_id, template in books.templates(c, project).items():
        if levels.get(book_id, 0) < books.COMMENT:
            continue
        book = books.working(c, project, book_id)
        flat = {t["id"]: t for t in links.flat(book)}
        for topic, text in _prose(book).items():
            for key in {stem(w) for w, _ in _words(text)}:
                places[key].append({"id": topic, "nr": flat[topic]["nr"], "title": flat[topic]["title"], "book": template["title"]})
    known = {stem(w) for e in _known(c, project).values() for w in concepts.words(e)}
    for r in rows:
        key = stem(r["word"])
        if places[key] and key not in known:
            says = json.loads(r["data"])
            result["terms"].append({"id": r["id"], "word": r["word"], "says": says["says"], "kind": says.get("kind", ""), "note": says.get("note", ""),
                                    "same": says.get("same", "") if says.get("same") in model["concept"] else "", "places": places[key][:8], "more": max(0, len(places[key]) - 8)})
    return result


def searched(c, project: str) -> bool:
    return c.execute("SELECT 1 FROM term_hints WHERE project = ? LIMIT 1", (project,)).fetchone() is not None


def _row(c, account: dict, project: str, hint: str) -> dict:
    levels = _open(c, account, project)
    row = c.execute("SELECT * FROM term_hints WHERE project = ? AND id = ? AND status = 'open'", (project, hint)).fetchone()
    if not row or levels.get(row["book"], 0) < books.COMMENT:
        raise books.NotFound("Dieser Hinweis ist schon erledigt.")
    return dict(row)


def add(c, account: dict, project: str, hint: str, name: str, kind: str, note: str) -> str:
    """Als neuen Begriff aufnehmen. Er gilt sofort als bestätigt, eine Person hat ihn geschrieben."""
    _row(c, account, project, hint)
    there = concepts.entries(c, project)["concept"]
    base = concepts.slug(name)
    key = next(k for k in (base, *(f"{base}-{n}" for n in range(2, 5000))) if k not in there)
    concepts.save(c, account, project, "concept", key, concepts.Concept(kind=kind, texts={languages.MAIN: concepts.ConceptText(name=name, note=note)}), 0)
    _done(c, account, project, [hint], "taken")
    return key


def join(c, account: dict, project: str, hint: str, concept: str) -> None:
    """Als weiteres Wort für einen vorhandenen Begriff merken. Ob der bestätigt ist, ändert sich dadurch nicht."""
    row = _row(c, account, project, hint)
    concepts.also(c, account, project, concept, row["word"])
    _done(c, account, project, [hint], "taken")


def ignore(c, account: dict, project: str, hints: list[str]) -> None:
    for hint in hints:
        _row(c, account, project, hint)
    _done(c, account, project, hints, "ignored")


def _done(c, account: dict, project: str, hints: list[str], status: str) -> None:
    c.executemany("UPDATE term_hints SET status = ?, who = ?, at = ? WHERE project = ? AND id = ?", [(status, account["id"], db.now(), project, h) for h in hints])


def count(c, account: dict, project: str) -> int:
    """Offene Hinweise für das Menü. Genauer zählt erst die Seite."""
    levels = books.levels(c, account, project)
    if levels.get(CORE, 0) < books.EDIT:
        return 0
    return sum(levels.get(r["book"], 0) >= books.COMMENT for r in c.execute("SELECT book FROM term_hints WHERE project = ? AND status = 'open'", (project,)))

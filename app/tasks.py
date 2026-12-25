"""Aufgaben: Ändert sich die vollständige Dokumentation, müssen die Bücher der Zielgruppen nachziehen.

work.py ruft look() auf, sobald ein geänderter Abschnitt zur Ruhe gekommen ist. Verglichen wird mit dem Stand, bis zu dem alles erledigt ist
(marks.base). So fassen sich mehrere Änderungen zusammen, und eine zurückgenommene Änderung nimmt ihre Aufgaben mit.
Je Änderung sucht docsi die betroffenen Stellen der anderen Bücher (spots.py). Was keine Stelle hat, wird je Buch eine Aufgabe „Gehört das hinein?“.
Geändert wird nie von selbst. Aufgaben stehen in einer eigenen Tabelle, die books.py nicht kennt, und kommen deshalb nie in ein Release.
"""
import asyncio
import difflib
import json
import logging
import re
from collections import Counter

import books
import conflicts
import database as db
import links
import llm
import paragraphs
import spots as places
import style
import tables
from book_template import CORE_ID

CALM = 180            # Sekunden ohne weitere Änderung, bis verglichen wird
MOST = 12             # so viele Änderungen je Abschnitt prüft die KI einzeln, der Rest steht gesammelt in einer Aufgabe
PAIRS = 2_500         # Vergleiche beim Zuordnen von vorher und nachher
DONE = 100            # so viele erledigte zeigt die Seite
_busy: set[str] = set()
_log = logging.getLogger(__name__)


# ---------- Was hat sich geändert? ----------
def passages(topic: dict) -> list[list[str]]:
    """Ein Abschnitt als Liste [Wortlaut, lesbarer Text]."""
    one = {"chapters": [{**{k: topic[k] for k in ("id", "title", "text")}, **({"tables": topic["tables"]} if topic.get("tables") else {})}]}
    return [[s["text"], s.get("named") or s["text"]] for s in conflicts.passages(one)]


def _bare(text: str) -> list[str]:
    return re.findall(r"\w+(?:[.,:/-]\w+)*", paragraphs.readable(text).casefold())


def _typo(a: str, b: str) -> bool:
    """Ein Buchstabe Unterschied in einem längeren Wort ohne Ziffern."""
    if min(len(a), len(b)) < 6 or a[0] != b[0] or re.search(r"\d", a + b) or abs(len(a) - len(b)) > 1:
        return False
    moves = [m for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if m[0] != "equal"]
    return len(moves) == 1 and max(moves[0][2] - moves[0][1], moves[0][4] - moves[0][3]) == 1


def same(a: str, b: str) -> bool:
    """Nur Format, Satzzeichen, Großschreibung oder ein Tippfehler?"""
    x, y = _bare(a), _bare(b)
    return len(x) == len(y) and all(p == q or _typo(p, q) for p, q in zip(x, y))


def changes(before: list[list[str]], after: list[list[str]]) -> list[list[str]]:
    """[[vorher, nachher]], leer steht für neu oder entfallen. Verschobenes zählt nicht."""
    a, b = Counter(r for _, r in before), Counter(r for _, r in after)
    old, found = list((a - b).elements()), []
    new = list((b - a).elements())
    near = len(old) * len(new) <= PAIRS   # sehr große Umbauten nicht einzeln zuordnen
    for text in new:
        like = max(old, key=lambda o: _like(o, text), default="") if near else ""
        if like and _like(like, text) >= .45:
            old.remove(like)
            if not same(like, text):
                found.append([like, text])
        else:
            found.append(["", text])
    return found + [[text, ""] for text in old]


def _like(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def remember(c, project: str, topic: str, row) -> None:
    """Vor der ersten Änderung eines Abschnitts der vollständigen Dokumentation: den bisherigen Stand merken. books.save_topic() ruft das auf."""
    old = passages({"id": topic, "title": "", "text": row["text"] if row else "", "tables": json.loads(row["tables"]) if row else []})
    c.execute("INSERT OR IGNORE INTO marks (project, topic, base, since, seen, at) VALUES (?, ?, ?, ?, ?, ?)",
              (project, topic, db.dumps(old), db.now(), db.dumps(old), row["at"] if row else ""))


# ---------- Vergleichen im Hintergrund ----------
def waiting(c, project: str | None = None, calm: int = CALM) -> list[tuple[str, str]]:
    """(Projekt, Abschnitt) mit Änderungen, die noch niemand verglichen hat."""
    rows = c.execute("SELECT m.project, m.topic FROM marks m JOIN topics t ON t.project = m.project AND t.id = m.topic JOIN projects p ON p.id = m.project "
                     "WHERE t.at > m.at AND t.at <= ? AND p.removed IS NULL AND (? IS NULL OR m.project = ?) ORDER BY t.at", (db.now(seconds=-calm), project, project))
    return [(r["project"], r["topic"]) for r in rows]


async def look(project: str | None = None, calm: int = CALM) -> None:
    """Alles vergleichen, was zur Ruhe gekommen ist."""
    def collect():
        with db.read() as c:
            return waiting(c, project, calm)
    broken = ""
    for found in await asyncio.to_thread(collect):
        name = "/".join(found)
        if name in _busy:
            continue
        _busy.add(name)
        try:
            broken = await _compare(*found, broken)
        except Exception:   # Ein Abschnitt darf die übrigen nicht aufhalten
            _log.exception("Vergleich mit den anderen Büchern fehlgeschlagen")
        finally:
            _busy.discard(name)


def _collect(project: str, topic: str) -> dict | None:
    with db.read() as c:
        mark = c.execute("SELECT * FROM marks WHERE project = ? AND topic = ?", (project, topic)).fetchone()
        at = c.execute("SELECT at FROM topics WHERE project = ? AND id = ?", (project, topic)).fetchone()["at"]
        here = next((t for t in links.flat(books.working(c, project, CORE_ID)) if t["id"] == topic), None)
        now = passages(here) if here else []   # herausgenommen: Der Text gilt nicht mehr
        others = {b: books.working(c, project, b) for b in books.templates(c, project) if b != CORE_ID}
        filled = {b: book for b, book in others.items() if any(t["text"].strip() or t.get("tables") for t in links.flat(book))}
        decided = c.execute("SELECT book, topic, changes, spot FROM tasks WHERE project = ? AND source = ? AND status != 'open' AND at >= ?", (project, topic, mark["since"])).fetchall()
        sources = [(r["book"], r["topic"]) for r in c.execute("SELECT book, topic, sources FROM fills WHERE project = ? AND status = 'done'", (project,)) if topic in json.loads(r["sources"])]
        return {"at": at, "now": now, "changes": changes(json.loads(mark["base"]), now), "sources": sources, "books": list(filled),
                "spots": [{**s, "book": b} for b, book in filled.items() for s in conflicts.passages(book)],
                "done": {(r["book"], r["topic"] if r["spot"] != "null" else "", *x) for r in decided for x in json.loads(r["changes"])}}


async def _compare(project: str, topic: str, broken: str) -> str:
    todo = await asyncio.to_thread(_collect, project, topic)
    found, general = [], {}   # general: Buch -> Änderungen ohne passende Stelle
    for n, (before, after) in enumerate(todo["changes"]):
        books_left = [b for b in todo["books"] if (b, "", before, after) not in todo["done"]]
        hits, note = [], ""
        if n < MOST:
            says = {"kind": "Neuer Stand der vollständigen Dokumentation" if after else "Aus der vollständigen Dokumentation entfallen, gilt nicht mehr", "text": after or before, "quote": ""}
            hits, _, note, broken = await places.look(says, [s for s in todo["spots"] if s["book"] in books_left], broken)
        for s in hits:
            if s["verdict"] != "known" or not after:
                if (s["book"], s["topic"], before, after) not in todo["done"]:
                    found.append({"book": s["book"], "topic": s["topic"], "changes": [[before, after]], "note": note,
                                  "spot": {k: s[k] for k in ("kind", "text", "verdict", "sure", "reason", "suggestion", "old", "new")}})
        for b in books_left:
            if not any(s["book"] == b for s in hits) and not any(d[0] == b and d[2:] == (before, after) for d in todo["done"]):
                general.setdefault(b, []).append([before, after])
    for b, list_ in general.items():
        mine = [t for book, t in todo["sources"] if book == b]
        found.append({"book": b, "topic": mine[0] if len(mine) == 1 else "", "changes": list_, "note": "", "spot": None})
    await asyncio.to_thread(_store, project, topic, todo, found)
    return broken


def _store(project: str, topic: str, todo: dict, found: list[dict]) -> None:
    with db.write() as c:
        now = c.execute("SELECT at FROM topics WHERE project = ? AND id = ?", (project, topic)).fetchone()
        if not now or now["at"] != todo["at"]:
            return   # inzwischen weitergeschrieben, dann kommt es noch einmal dran
        c.execute("DELETE FROM tasks WHERE project = ? AND source = ? AND status = 'open'", (project, topic))
        for t in found:
            c.execute("INSERT INTO tasks (id, project, source, book, topic, changes, spot, note, made) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (db.new_id(), project, topic, t["book"], t["topic"], db.dumps(t["changes"]), db.dumps(t["spot"]), t["note"][:500], db.now()))
        c.execute("UPDATE marks SET seen = ?, at = ? WHERE project = ? AND topic = ?", (db.dumps(todo["now"]), todo["at"], project, topic))
        _settle(c, project, topic)


def _settle(c, project: str, topic: str) -> None:
    """Ist nichts mehr offen, gilt der verglichene Stand als erledigt."""
    if not c.execute("SELECT 1 FROM tasks WHERE project = ? AND source = ? AND status = 'open'", (project, topic)).fetchone():
        c.execute("UPDATE marks SET base = seen, since = ? WHERE project = ? AND topic = ?", (db.now(), project, topic))


# ---------- Lesen ----------
def read(c, account: dict, project: str) -> dict:
    """Aufgaben der Bücher, die dieses Konto bearbeitet. Worum es geht, sieht nur, wer die vollständige Dokumentation lesen darf."""
    books.project_row(c, project)
    levels = {b: n for b, n in books.levels(c, account, project).items() if n >= books.EDIT and b != CORE_ID}
    if not levels and books.levels(c, account, project).get(CORE_ID, 0) < books.EDIT:
        raise books.NotFound("Nicht gefunden, oder Sie haben dafür keine Rechte.")
    core = books.levels(c, account, project).get(CORE_ID, 0) >= books.COMMENT
    at, spots, names = {}, set(), {}
    for b, template in books.templates(c, project).items():
        if b in levels or b == CORE_ID and core:
            book = books.working(c, project, b)
            names[b] = template["title"]
            at |= {t["id"]: {"id": t["id"], "nr": t["nr"], "title": t["title"], "book": b} for t in links.flat(book)}
            spots |= {(s["topic"], s["text"]) for s in conflicts.passages(book)} if b != CORE_ID else set()
    people, result = {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM accounts")}, []
    rows = c.execute("SELECT * FROM tasks WHERE project = ? ORDER BY status != 'open', COALESCE(at, made) DESC, rowid", (project,)).fetchall()
    closed = 0
    for r in rows:
        if r["book"] not in names or r["book"] == CORE_ID:
            continue
        closed += r["status"] != "open"
        if closed > DONE:
            break
        spot = json.loads(r["spot"])
        result.append({**{k: r[k] for k in ("id", "book", "status", "made", "at")}, "title": names[r["book"]], "where": at.get(r["topic"]), "who": people.get(r["who"], ""),
                       "source": at.get(r["source"]) if core else None, "changes": json.loads(r["changes"]) if core else None, "reason": r["reason"] if core else "", "note": r["note"],
                       "spot": spot and {"kind": spot["kind"], "text": spot["text"], "gone": (r["topic"], spot["text"]) not in spots,
                                         **({**{k: spot[k] for k in ("verdict", "sure", "reason", "suggestion")}, "lost": conflicts.lost(spot)} if core else {"verdict": "", "sure": False, "reason": "", "suggestion": "", "lost": []})}})
    return {"tasks": result, "topics": [{**t, "title_of_book": names[t["book"]]} for t in at.values() if t["book"] in levels]}


def counts(c, project: str, levels: dict[str, int]) -> dict[str, dict[str, int]]:
    """{Buch: {Abschnitt oder "": Zahl}} der offenen Aufgaben, für Bücher, die das Konto bearbeitet."""
    result: dict[str, dict[str, int]] = {}
    for r in c.execute("SELECT book, topic, COUNT(*) AS n FROM tasks WHERE project = ? AND status = 'open' GROUP BY book, topic", (project,)):
        if levels.get(r["book"], 0) >= books.EDIT:
            result.setdefault(r["book"], {})[r["topic"]] = r["n"]
    return result


# ---------- Erledigen ----------
def _task(c, account: dict, project: str, task: str) -> dict:
    row = c.execute("SELECT * FROM tasks WHERE project = ? AND id = ?", (project, task)).fetchone()
    if not row:
        raise books.NotFound("Diese Aufgabe gibt es nicht mehr. Vielleicht hat sich die vollständige Dokumentation noch einmal geändert.")
    books.require(c, account, project, row["book"], books.EDIT)
    books.project_row(c, project)
    return dict(row)


def _close(c, account: dict, row: dict, status: str, reason: str = "") -> None:
    c.execute("UPDATE tasks SET status = ?, reason = ?, who = ?, at = ? WHERE id = ?", (status, reason, account["id"], db.now(), row["id"]))
    _settle(c, row["project"], row["source"])


def decide(c, account: dict, project: str, task: str, status: str, reason: str) -> None:
    """done: schon angepasst. ignored: betrifft das Buch nicht, mit Begründung."""
    row = _task(c, account, project, task)
    if status == "ignored" and not reason:
        raise books.Conflict("Bitte kurz begründen, warum die Änderung dieses Buch nicht betrifft.")
    _close(c, account, row, status, reason)


def apply(c, account: dict, project: str, task: str, text: str) -> None:
    """Die betroffene Stelle ersetzen, nur wenn sie noch genau einmal so dasteht."""
    row = _task(c, account, project, task)
    spot = json.loads(row["spot"])
    if not spot:
        raise books.Conflict("Zu dieser Aufgabe gehört keine bestimmte Stelle.")
    places.replace(c, account, project, {**spot, "topic": row["topic"]}, text)
    _close(c, account, row, "done")


def take(c, account: dict, project: str, task: str, topic: str, text: str) -> None:
    """Als neuen Absatz ans Ende eines Abschnitts dieses Buchs."""
    row = _task(c, account, project, task)
    if books.book_of_topic(c, project, topic) != row["book"]:
        raise books.Conflict("Dieser Abschnitt gehört zu einem anderen Buch.")
    parts = tables.paragraphs(text)
    places.save(c, account, project, topic, lambda now, own: ("\n\n".join([now.rstrip(), *parts]).strip(), own))
    _close(c, account, row, "done")


async def wording(account: dict, project: str, task: str, topic: str) -> dict:
    """Die KI schreibt die Änderung als Absatz für die Zielgruppe: {text, lost}. Gespeichert wird nichts."""
    def collect():
        with db.read() as c:
            row = _task(c, account, project, task)
            if books.levels(c, account, project).get(CORE_ID, 0) < books.COMMENT:
                raise books.NotFound("Die KI schreibt auf Grundlage der vollständigen Dokumentation. Dafür fehlt Ihnen das Leserecht.")
            book = books.working(c, project, row["book"])
            here = next((t for t in links.flat(book) if t["id"] == topic), None)
            if not here:
                raise books.NotFound("Diesen Abschnitt gibt es nicht.")
            return row, book, here, books.vocabulary(c, project)
    row, book, here, terms = await asyncio.to_thread(collect)
    now = "\n\n".join(after for _, after in json.loads(row["changes"]) if after)
    if not now:
        raise books.Conflict("Hier ist nur etwas entfallen. Bitte im Abschnitt von Hand streichen.")
    answer = await llm.ask("llm-word-task", llm.task_messages(now, book["audience"], here, style.limit(here["type"]), terms), llm.settings(), topic=topic)
    text = links.LINK.sub(lambda m: m[1], re.sub(r"^\s*<aenderung>\s*|\s*</aenderung>\s*$", "", answer["text"])).strip()
    return {"text": text[:5000], "lost": style.lost(now, text)}

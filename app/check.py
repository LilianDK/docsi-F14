"""Prüfung eines ganzen Buchs vor dem Release: was doppelt ist, sich widerspricht, fehlt oder noch offen ist.

Findet nur und schlägt vor, geändert wird nichts. Punkte halten ein Release nicht auf. Wer sie stehen lässt, sagt warum, und das steht dann am Release.
Ähnliche Absätze sucht die App selbst (gleiche Wörter, dazu Bedeutung mit Embedding-Modell). Das große Modell beurteilt nur diese Paare.
"""
import asyncio
import json
import math
import re
from collections import Counter
from datetime import date

import books
import database as db
import fill
import links
import llm
import marks
import paragraphs
import similar
import style
import translate
import vectors
from book_template import CORE_ID

MAX_PAIRS = 60          # mehr liest niemand auf einmal, der Rest rückt nach
MAX_MEANING = 1500      # Absätze, bis zu denen auch die Bedeutung verglichen wird. Darüber dauert es zu lange, es zählen die Wörter
_OPEN = re.compile(r"(?<!\w)(?:Offen:|TODO\b|TBD\b)[^\n]*")
_DAY = re.compile(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)|(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")


# ---------- Ähnliche Absätze ----------
def _paragraphs(topics: list[dict]) -> list[tuple[dict, str, str]]:
    return [(t, p, r) for t in topics for p, r in paragraphs.comparable(t["text"])]


def _near_words(all_: list[tuple[dict, str, str]]) -> dict[tuple[int, int], float]:
    """Paare mit fast denselben Wörtern, gerechnet wie similar.same_words(). Jedes Wortstück ist ein Bit, so geht es auch bei tausenden Absätzen."""
    bit: dict[str, int] = {}
    rows = []
    for n, (_, _, r) in enumerate(all_):
        own = similar.pieces(r)
        rows.append((len(own), n, sum(1 << bit.setdefault(p, len(bit)) for p in own)))
    rows.sort()
    found, least = {}, similar.SAME_WORDS ** 2
    for i, (size, n, mask) in enumerate(rows):
        for more, m, other in rows[i + 1:]:
            if size < least * more:   # zu verschieden lang, und danach werden sie nur länger
                break
            same = (mask & other).bit_count()
            if same * same >= least * size * more and same:
                found[min(m, n), max(m, n)] = same / math.sqrt(size * more)
    return found


def _near_meaning(all_: list[tuple[dict, str, str]], near: dict, limit: float) -> dict[tuple[int, int], float]:
    """Paare mit ähnlicher Bedeutung. Genau gerechnet wird nur, wo die Vorzeichen der Vektoren weitgehend gleich sind. Das spart fast die ganze Arbeit."""
    own = [near.get(paragraphs.key(r)) for _, _, r in all_]
    signs = [v and sum(1 << i for i, x in enumerate(v) if x > 0) for v in own]
    apart = math.acos(min(limit, 1)) / math.pi + .1   # so viele Vorzeichen dürfen verschieden sein, mit Reserve
    found = {}
    for n, b in enumerate(own):
        for m in range(n) if b else ():
            a = own[m]
            if a and len(a) == len(b) and (signs[m] ^ signs[n]).bit_count() <= apart * len(b) and (score := math.sumprod(a, b)) >= limit:
                found[m, n] = score
    return found


def _place(topic: dict, text: str) -> dict:
    return {**{k: topic[k] for k in ("id", "nr", "title")}, "text": text}


def _pairs(topics: list[dict], near: dict | None = None, limit: float | None = None) -> list[dict]:
    """[{key, a, b}], die ähnlichsten zuerst. a steht im Buch vor b."""
    all_ = _paragraphs(topics)
    found = _near_words(all_)
    if limit is not None:
        for pair, score in _near_meaning(all_, near, limit).items():
            found[pair] = max(score, found.get(pair, 0))
    result = {}
    for (m, n), _ in sorted(found.items(), key=lambda x: (-x[1], x[0])):
        a, b = all_[m], all_[n]
        if not similar.parallel(a[2], b[2]):
            key = paragraphs.key(f"pair {a[0]['id']} {a[1]} {b[0]['id']} {b[1]}")
            result.setdefault(key, {"key": key, "a": _place(a[0], a[1]), "b": _place(b[0], b[1])})
    return list(result.values())


# ---------- Was sich ohne KI feststellen lässt ----------
def _point(kind: str, topic: dict | None, text: str = "", **more) -> dict:
    at = {k: topic[k] for k in ("id", "nr", "title")} if topic else {"id": "", "nr": "", "title": ""}
    return {"key": paragraphs.key(f"{kind} {at['id']} {more.get('what', '')} {text}"), "kind": kind, **at, "text": text, **more}


def _expired(text: str) -> str:
    """Das jüngste Datum im Abschnitt zum Support, wenn es vorbei ist."""
    days = []
    for m in _DAY.finditer(text):
        try:
            days.append(date(*map(int, (m[3], m[2], m[1]) if m[3] else (m[4], m[5], m[6]))))
        except ValueError:
            pass   # kein richtiges Datum
    return f"{max(days):%d.%m.%Y}" if days and max(days) < date.today() else ""


def _words(topic: dict) -> str:
    return "\n\n".join([topic["text"], *(c["t"] for t in topic.get("tables", []) for row in t["rows"] for c in row if c)])


def _points(c, project: str, book_id: str, topics: list[dict], terms: list[dict]) -> list[dict]:
    known, found = {t["id"] for t in topics}, []
    asked = Counter(r["topic"] for r in c.execute("SELECT topic FROM comments WHERE project = ? AND parent IS NULL AND done = 0", (project,)))
    must = f"{book_id}-produkt-"
    for t in topics:
        for p in dict.fromkeys(paragraphs.prose(t["text"])):
            found += [_point("link", t, p, what=m[0], label=m[1]) for m in links.LINK.finditer(p) if m[2][0] == "#" and m[2][1:] not in known]
            found += [_point("word", t, p, what=wrong, right=right) for wrong, right in dict.fromkeys(style.wrong_words(marks.bare(p, code=True), terms))]
        found += [_point("open", t, m[0].strip()[:300]) for m in _OPEN.finditer(_words(t))]
        if asked[t["id"]]:
            found.append(_point("comments", t, what=str(asked[t["id"]]), count=asked[t["id"]]))
        if t["id"].startswith(must) and not t["text"].strip() and not t.get("tables"):
            found.append(_point("missing", t))
        if t["id"] == f"{must}support" and (day := _expired(_words(t))):
            found.append(_point("expired", t, what=day, day=day))
    at = {t["id"]: t for t in topics}
    found += [_point("draft", at[r["topic"]]) for r in fill.open_drafts(c, project) if r["topic"] in at]
    if count := c.execute("SELECT COUNT(*) FROM tasks WHERE project = ? AND book = ? AND status = 'open'", (project, book_id)).fetchone()[0]:
        found.append(_point("task", None, what=str(count), count=count))
    for lang, n in translate.about(c, project, book_id, books.complete(c, project, book_id)).items():
        if left := n["total"] - n["checked"]:
            found.append(_point("translation", None, what=f"{lang} {left} {n['total'] - n['done']}", lang=lang, count=left, missing=n["total"] - n["done"]))
    if book_id == CORE_ID:
        rows = c.execute("SELECT s.id, s.n, COUNT(*) AS count FROM sheet_rows r JOIN sheets s ON s.id = r.sheet WHERE s.project = ? AND s.closed IS NULL AND r.status = 'open' "
                         "GROUP BY s.id ORDER BY s.n", (project,))
        found += [_point("sheet", None, what=f"{r['id']} {r['count']}", sheet=r["id"], n=r["n"], count=r["count"]) for r in rows]
    return list({p["key"]: p for p in found}.values())


def _hints(book_id: str, topics: list[dict], terms: list[dict]) -> dict:
    """Nur zur Kenntnis: leere Abschnitte und Absätze, die sich klarer schreiben lassen."""
    at = lambda t: {k: t[k] for k in ("id", "nr", "title")}   # noqa: E731
    parents = {t["parent"] for t in topics}
    empty = [at(t) for t in topics if t["id"] not in parents and not t["text"].strip() and not t.get("tables") and not t["id"].startswith(f"{book_id}-produkt-")]
    rough = [{**at(t), "count": n} for t in topics if (n := sum(bool(style.notes(p, t["type"], [])) for p in dict.fromkeys(paragraphs.prose(t["text"]))))]
    return {"empty": empty, "style": rough}


# ---------- Prüfen ----------
def _notes(c, project: str, book: str) -> dict[str, dict]:
    return {r["key"]: dict(r) for r in c.execute("SELECT * FROM check_notes WHERE project = ? AND book = ?", (project, book))}


def _merge(points: list[dict], pairs: list[dict], notes: dict[str, dict]) -> list[dict]:
    """Paare und Punkte mit dem, was dazu schon entschieden ist. Was die KI als verschieden beurteilt, ist kein Punkt mehr."""
    result = []
    for pair in pairs:
        verdict = json.loads(notes[pair["key"]]["verdict"]) if pair["key"] in notes else None
        if not verdict or verdict["verdict"] != "related":
            result.append({**pair, "kind": (verdict or {}).get("verdict", "similar"), "verdict": verdict})
    order = ("conflict", "double", "similar", "link", "missing", "expired", "draft", "task", "translation", "open", "word", "comments", "sheet")
    result = sorted([*result[:MAX_PAIRS], *points], key=lambda p: order.index(p["kind"]))
    return [{**p, "reason": notes[p["key"]]["reason"] if p["key"] in notes else ""} for p in result]


def _stand(topics: list[dict]) -> str:
    return paragraphs.key(db.dumps([[t["id"], t["text"]] for t in topics]))


async def run(account: dict, project: str, book: str) -> dict:
    """{points, hints, meaning}. meaning: ok, off (ohne Embedding-Modell) oder big (zu viele Absätze)."""
    model = llm.embed_model() if llm.embed_ready() else ""

    def collect():
        with db.read() as c:
            books.require(c, account, project, book, books.COMMENT)
            books.project_row(c, project)
            topics = links.flat(books.working(c, project, book))
            whole = links.flat(books.complete(c, project, book))
            row = c.execute("SELECT * FROM checks WHERE project = ? AND book = ? AND stand = ? AND model = ?", (project, book, _stand(topics), model)).fetchone()
            return topics, whole, books.vocabulary(c, project), row and json.loads(row["pairs"]), vectors.stored(c, project, model) if model and not row else {}
    topics, whole, terms, pairs, near = await asyncio.to_thread(collect)
    count = await asyncio.to_thread(lambda: len(_paragraphs(topics)))
    meaning = "off" if not model else "big" if count > MAX_MEANING else "ok"
    if pairs is None:
        limit = None
        if meaning == "ok":
            try:
                limit = await vectors.limit()
                if limit is not None:
                    near |= await vectors.of({k: r for _, _, r in _paragraphs(topics) if (k := paragraphs.key(r)) not in near})
            except llm.EmbedError:
                limit = None
        if limit is None and meaning == "ok":
            meaning = "off"
        pairs = await asyncio.to_thread(_pairs, topics, near, limit)
        # Fiel das Modell nur gerade aus, steht hier keins. Dann sucht der nächste Aufruf noch einmal
        await asyncio.to_thread(_keep, project, book, _stand(topics), "" if meaning == "off" else model, pairs)

    def finish():
        with db.read() as c:
            points = _points(c, project, book, whole, terms)
            return {"points": _merge(points, pairs, _notes(c, project, book)), "hints": _hints(book, whole, terms), "meaning": meaning}
    return await asyncio.to_thread(finish)


def _keep(project: str, book: str, stand: str, model: str, pairs: list[dict]) -> None:
    with db.write() as c:
        if c.execute("SELECT 1 FROM projects WHERE id = ?", (project,)).fetchone():
            c.execute("INSERT OR REPLACE INTO checks (project, book, stand, model, pairs) VALUES (?, ?, ?, ?, ?)", (project, book, stand, model, db.dumps(pairs)))


def _pair(c, account: dict, project: str, book: str, key: str) -> tuple[dict, dict, dict]:
    """(Paar, Abschnitt a, Abschnitt b), wenn beide Absätze noch genau so dastehen."""
    books.require(c, account, project, book, books.EDIT)
    books.project_row(c, project)
    row = c.execute("SELECT pairs FROM checks WHERE project = ? AND book = ?", (project, book)).fetchone()
    pair = next((p for p in json.loads(row["pairs"]) if p["key"] == key), None) if row else None
    topics = {t["id"]: t for t in links.flat(books.working(c, project, book))} if pair else {}
    if not pair or any(pair[s]["id"] not in topics or pair[s]["text"] not in topics[pair[s]["id"]]["text"] for s in "ab"):
        raise books.NotFound("Diese Stelle hat sich inzwischen geändert. Bitte noch einmal prüfen.")
    return pair, topics[pair["a"]["id"]], topics[pair["b"]["id"]]


async def judge(account: dict, project: str, book: str, key: str) -> dict:
    """Das große Modell beurteilt ein Paar: {verdict, reason, text, lost}. text ersetzt b. Bei Widersprüchen schlägt es nichts vor, denn was stimmt, weiß es nicht."""
    def collect():
        with db.read() as c:
            return _pair(c, account, project, book, key)
    pair, first, second = await asyncio.to_thread(collect)
    answer = await llm.ask("llm-check-release", llm.hint_messages(pair["b"]["text"], pair["a"]["text"], first, second), llm.settings(), topic=second["id"])
    verdict = similar.verdict(answer["text"], pair["b"]["text"], pair["a"]["text"], first)

    def store():
        with db.write() as c:
            _pair(c, account, project, book, key)
            c.execute("INSERT INTO check_notes (project, book, key, verdict) VALUES (?, ?, ?, ?) ON CONFLICT (project, book, key) DO UPDATE SET verdict = excluded.verdict",
                      (project, book, key, db.dumps(verdict)))
    await asyncio.to_thread(store)
    return verdict


def leave(c, account: dict, project: str, book: str, key: str, reason: str) -> None:
    """Einen Punkt mit Begründung so lassen. Ohne Begründung ist er wieder offen. key gilt für genau diesen Wortlaut."""
    books.require(c, account, project, book, books.EDIT)
    books.project_row(c, project)
    c.execute("INSERT INTO check_notes (project, book, key, reason, who, at) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (project, book, key) "
              "DO UPDATE SET reason = excluded.reason, who = excluded.who, at = excluded.at", (project, book, key, reason, account["id"], db.now()))


# ---------- Beim Einfrieren ----------
def left(c, account: dict, project: str, book: str, why: str) -> list[dict]:
    """Was offen bleibt, mit Begründung, zum Festhalten am Release: [{kind, id, nr, title, other, reason}]. why gilt für alle Punkte ohne eigene Begründung."""
    books.require(c, account, project, book, books.EDIT)
    working, whole = links.flat(books.working(c, project, book)), links.flat(books.complete(c, project, book))
    row = c.execute("SELECT pairs FROM checks WHERE project = ? AND book = ? AND stand = ?", (project, book, _stand(working))).fetchone()
    pairs = json.loads(row["pairs"]) if row else _pairs(working)
    points = _merge(_points(c, project, book, whole, books.vocabulary(c, project)), pairs, _notes(c, project, book))
    if not why and any(not p["reason"] for p in points):
        raise books.Conflict("Die Prüfung hat noch offene Punkte. Bitte lösen oder begründen, warum sie so bleiben.")
    result = []
    for p in points:   # nur Ort und Art. Wortlaut von Kommentaren und offenen Stellen gehört nicht hierher
        at, other = (p["b"], p["a"]) if "a" in p else (p, None)
        result.append({"kind": p["kind"], **{k: at[k] for k in ("id", "nr", "title")}, "other": {k: other[k] for k in ("id", "nr", "title")} if other else None,
                       "reason": p["reason"] or why})
    return result

"""Bücher übersetzen. Jede Übersetzung hängt am Original in der Hauptsprache. Den Weg zurück, vom Englischen ins Original, geht both_ways.py.

Übersetzt wird Stück für Stück: Überschrift, Absatz, Tabellenzelle, Beschriftung, Angabe auf dem Deckblatt. Der Schlüssel eines Stücks ist sein
Wortlaut. Ändert sich ein Absatz, passt nur seine Übersetzung nicht mehr. Dann schreibt die KI eine neue und bekommt die alte als Vorlage.
Die alte bleibt gespeichert, nichts von Hand Verbessertes geht verloren. Bis jemand eine Übersetzung bestätigt, gilt sie als maschinell.
Code, Befehle, Linkziele und Platzhalter bleiben, wie sie sind. work.py ruft later() regelmäßig auf.
"""
import asyncio
import difflib
import json
import logging
import re
from collections import Counter

import books
import both_ways
import database as db
import figures
import languages
import links
import llm
import paragraphs
import tables
from api.common import LLM_ERRORS

COVER = "deckblatt"      # so heißt alles, was zu keinem Abschnitt gehört: Buchtitel, Deckblatt, Abkürzungen
BATCH, CHARS = 12, 3_000   # so viele Stücke und Zeichen gehen zusammen an die KI
CALM = 180               # Sekunden ohne weitere Änderung, bis eine Änderung von selbst übersetzt wird
MOST = 20_000            # Zeichen je Übersetzung
_running: dict[str, asyncio.Task] = {}
_log = logging.getLogger(__name__)
_WORD = re.compile(r"[^\W\d_]{2,}")
_TECHNICAL = re.compile(r"[A-Z0-9_./:{}<>*-]+|\S*[_/{}@\\]\S*|\S+\.\S+")   # einzelne Kennung, Pfad, Adresse
_FIGURE = re.compile(r"^([ \t]*(?:titel|beschreibung|accTitle\s*|accDescr\s*):[ \t]*)(.*?)([ \t]*)$", re.M | re.I)
_NOT = re.compile(r"\b(?:nicht|nie|niemals|kein\w*|ohne|weder)\b", re.I)
_NOT_THERE = re.compile(r"\b(?:not|never|no|none|cannot|without|neither|nor|un\w+)\b|n't\b", re.I)


# ---------- Stücke ----------
def key(text: str) -> str:
    return paragraphs.key(text)


def _needs(text: str) -> bool:
    plain = text.strip()
    return bool(_WORD.search(plain)) and not _TECHNICAL.fullmatch(plain) and not re.fullmatch(r"`[^`\n]+`", plain)


def _paragraph(text: str, change) -> str:
    """Ein Absatz. Code bleibt, in Abbildungen zählen nur Titel und Beschreibung."""
    if paragraphs.CODE.match(text):
        return _FIGURE.sub(lambda m: m[1] + change(m[2]) + m[3], text) if figures.BLOCK.search(text) else text
    return text if tables.SPOT.fullmatch(text) else change(text)


def _table(table: dict, change) -> dict:
    """In Tabellen, die docsi selbst füllt, stehen Namen und Versionen. Dort zählen nur Beschriftung und Kopf."""
    rows = [[c and {**c, "t": change(c["t"]) if not c.get("m") and (i < table["head"] or not table.get("auto")) else c["t"]} for c in row] for i, row in enumerate(table["rows"])]
    return {**table, "caption": change(table["caption"]), "rows": rows}


def own(topic: dict, change) -> dict:
    """Ein Abschnitt für sich, jedes Stück durch change(Text) ersetzt."""
    return {**topic, "title": change(topic["title"]), "text": "\n\n".join(_paragraph(p, change) for p in tables.paragraphs(topic["text"])),
            **({"tables": [_table(x, change) for x in topic["tables"]]} if topic.get("tables") else {})}


def walk(book: dict, change) -> dict:
    """Das Buch noch einmal, jedes Stück durch change(Text, Abschnitt) ersetzt. Alle Wege durch ein Buch laufen hier entlang."""
    cover = lambda text: change(text, COVER)   # noqa: E731

    def topic(t: dict) -> dict:
        return {**own(t, lambda text: change(text, t["id"])), **({"sections": [topic(s) for s in t["sections"]]} if t.get("sections") else {})}
    audience, layout = book.get("audience"), book.get("layout")
    if layout:
        layout = {**layout, **{k: cover(layout[k]) for k in ("header", "footer") if layout.get(k)},
                  "blocks": [{**b, **{k: cover(b[k]) for k in ("text", "alt") if b.get(k) and b["kind"] != "qr"}} for b in layout["blocks"]]}
    return {**book, "title": cover(book["title"]), "cover": {k: cover(v) if k in ("title", "subtitle", "text", "level") else v for k, v in book["cover"].items()},
            **({"layout": layout} if layout else {}), **({"audience": {**audience, "name": cover(audience["name"])}} if audience else {}), "chapters": [topic(t) for t in book["chapters"]],
            **({"abbr": [{**a, "long": cover(a["long"]), "note": cover(a["note"])} for a in book["abbr"]]} if book.get("abbr") else {})}


def pieces(book: dict) -> dict[str, dict[str, str]]:
    """{Abschnitt: {Schlüssel: Wortlaut}} in Lesereihenfolge. Was mehrfach vorkommt, steht nur einmal da."""
    found, seen = {}, set()

    def note(text: str, topic: str) -> str:
        if _needs(text) and (k := key(text)) not in seen:
            seen.add(k)
            found.setdefault(topic, {})[k] = text
        return text
    walk(book, note)
    return found


def _rows(c, project: str, book: str, lang: str) -> dict:
    return {r["key"]: r for r in c.execute("SELECT * FROM translations WHERE project = ? AND book = ? AND lang = ?", (project, book, lang))}


def _count(todo: dict[str, dict[str, str]], rows: dict) -> dict[str, int]:
    keys = [k for list_ in todo.values() for k in list_]
    have = [rows[k] for k in keys if k in rows and rows[k]["status"] != "failed"]
    return {"total": len(keys), "done": len(have), "checked": sum(r["status"] == "checked" for r in have), "failed": sum(k in rows and rows[k]["status"] == "failed" for k in keys),
            "changed": sum(r["status"] == "machine" and r["old"] != "null" for r in have)}


def _orders(c, project: str, book: str) -> list:
    return [r for r in c.execute("SELECT * FROM book_languages WHERE project = ? AND book = ? ORDER BY lang", (project, book)) if r["lang"] in languages.OTHERS]


def apply(book: dict, rows: dict) -> dict:
    """Das Buch in der anderen Sprache. Was noch fehlt, steht in der Hauptsprache da."""
    texts = {k: r["text"] for k, r in rows.items() if r["status"] != "failed"}
    return walk(book, lambda text, _: texts.get(key(text), text))


def of_book(c, project: str, book_id: str, now: dict) -> dict[str, dict]:
    """{Sprache: {book, total, done, checked, failed, changed}} für Release und Export."""
    found = {}
    for order in _orders(c, project, book_id):
        rows = _rows(c, project, book_id, order["lang"])
        found[order["lang"]] = {"book": apply(now, rows), **_count(pieces(now), rows)}
    return found


def about(c, project: str, book_id: str, now: dict) -> dict[str, dict]:
    """Zahlen für die Oberfläche. stamp ändert sich mit jedem Text, dann lädt sie die Übersetzung neu."""
    found = {}
    for order in _orders(c, project, book_id):
        rows, todo = _rows(c, project, book_id, order["lang"]), pieces(now)
        found[order["lang"]] = {**_count(todo, rows), "stamp": key("".join(f"{k}{rows[k]['text'] if k in rows else ''}" for list_ in todo.values() for k in list_)),
                                "open": {t: n for t, list_ in todo.items() if (n := sum(k not in rows or rows[k]["status"] != "checked" for k in list_))}}
    return found


# ---------- Auftrag und Bearbeiten ----------
def _language(lang: str) -> None:
    if lang not in languages.OTHERS:
        raise books.NotFound("Diese Sprache gibt es nicht.")


def overview(c, account: dict, project: str, book_id: str, lang: str) -> dict:
    _language(lang)
    books.require(c, account, project, book_id, books.EDIT)
    books.project_row(c, project)
    now = books.complete(c, project, book_id)
    todo, rows = pieces(now), _rows(c, project, book_id, lang)
    order = next((r for r in _orders(c, project, book_id) if r["lang"] == lang), None)
    at = {t["id"]: t for t in links.flat(now)}
    topics = [{"id": t, "nr": at[t]["nr"] if t in at else "", "title": at[t]["title"] if t in at else "", **_count({t: list_}, rows)} for t, list_ in todo.items()]
    return {"on": bool(order), "paused": bool(order and order["paused"]), "problem": order["problem"] if order else "", **_count(todo, rows), "topics": topics}


def start(c, account: dict, project: str, book_id: str, lang: str) -> None:
    """Übersetzen oder weitermachen. Gescheitertes kommt noch einmal dran."""
    overview(c, account, project, book_id, lang)
    c.execute("INSERT INTO book_languages (project, book, lang, who, at) VALUES (?1, ?2, ?3, ?4, ?5) ON CONFLICT DO UPDATE SET paused = 0, problem = '', urgent = 1, who = ?4, at = ?5",
              (project, book_id, lang, account["id"], db.now()))
    c.execute("DELETE FROM translations WHERE project = ? AND book = ? AND lang = ? AND status = 'failed'", (project, book_id, lang))


def stop(c, account: dict, project: str, book_id: str, lang: str) -> None:
    books.require(c, account, project, book_id, books.EDIT)
    c.execute("UPDATE book_languages SET paused = 1 WHERE project = ? AND book = ? AND lang = ?", (project, book_id, lang))


def read(c, account: dict, project: str, book_id: str, lang: str) -> dict:
    """Die Working Version in der anderen Sprache, zum Lesen."""
    _language(lang)
    books.require(c, account, project, book_id, books.COMMENT)
    books.project_row(c, project)
    now = books.complete(c, project, book_id)
    if lang not in {r["lang"] for r in _orders(c, project, book_id)}:
        raise books.NotFound("Diese Übersetzung gibt es noch nicht.")
    found = apply(now, _rows(c, project, book_id, lang))
    return {**books.frozen(found), "audience": (found["audience"] or {}).get("name", "")}


def topic(c, account: dict, project: str, book_id: str, lang: str, topic_id: str) -> list[dict]:
    """Original und Übersetzung nebeneinander, in Lesereihenfolge."""
    _language(lang)
    books.require(c, account, project, book_id, books.EDIT)
    rows = _rows(c, project, book_id, lang)
    people = {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM accounts")}
    changeable, rewrites = both_ways.changeable(both_ways.saved_topics(c, project, book_id)), both_ways.states(c, project, book_id, lang)
    found = []
    for k, source in pieces(books.complete(c, project, book_id)).get(topic_id, {}).items():
        r = rows.get(k)
        found.append({"key": k, "source": source, "back": k in changeable, "rewrite": rewrites.get(k, ""), **({"text": r["text"], "status": r["status"], "note": r["note"], "old": json.loads(r["old"]), "who": people.get(r["who"], ""), "at": r["at"], "missing": problems(source, r["text"]) if r["text"] else []}
                                                     if r else {"text": "", "status": "open", "note": "", "old": None, "who": "", "at": "", "missing": []})})
    return found


def save(c, account: dict, project: str, book_id: str, lang: str, piece: str, text: str, both: bool = False) -> None:
    """Von Hand geschrieben oder verbessert. Gilt damit als geprüft. both: Auch das Original soll sich entsprechend ändern."""
    _language(lang)
    books.require(c, account, project, book_id, books.EDIT)
    topic_id, source = next(((t, list_[piece]) for t, list_ in pieces(books.complete(c, project, book_id)).items() if piece in list_), ("", None))
    if source is None:
        raise books.Conflict("Das Original hat sich inzwischen geändert. Bitte die Seite neu laden.")
    ordered = both and both_ways.order(c, account, project, book_id, lang, piece, text)
    if not both:
        both_ways.drop(c, project, book_id, lang, piece)
    before = c.execute("SELECT text FROM translations WHERE project = ? AND book = ? AND lang = ? AND key = ?", (project, book_id, lang, piece)).fetchone()
    if not ordered and (not before or before["text"] != text):
        both_ways.note(c, project, book_id, topic_id, languages.MAIN, lang, source, text, "", account["id"])
    c.execute("INSERT INTO translations (project, book, lang, key, source, text, status, who, at) VALUES (?1, ?2, ?3, ?4, ?5, ?6, 'checked', ?7, ?8) "
              "ON CONFLICT DO UPDATE SET text = ?6, status = 'checked', note = '', who = ?7, at = ?8", (project, book_id, lang, piece, source, text, account["id"], db.now()))


def again(c, account: dict, project: str, book_id: str, lang: str, piece: str) -> None:
    """Diese eine Übersetzung verwerfen und neu schreiben lassen."""
    books.require(c, account, project, book_id, books.EDIT)
    both_ways.drop(c, project, book_id, lang, piece)
    c.execute("DELETE FROM translations WHERE project = ? AND book = ? AND lang = ? AND key = ?", (project, book_id, lang, piece))
    c.execute("UPDATE book_languages SET paused = 0, urgent = 1, problem = '' WHERE project = ? AND book = ? AND lang = ?", (project, book_id, lang))


def checked(c, account: dict, project: str, book_id: str, lang: str, texts: dict[str, str]) -> None:
    """Bestätigen, was die Person gerade gelesen hat. Hat sich ein Text seitdem geändert, bleibt er offen."""
    books.require(c, account, project, book_id, books.EDIT)
    for piece, text in texts.items():
        c.execute("UPDATE translations SET status = 'checked', note = '', who = ?, at = ? WHERE project = ? AND book = ? AND lang = ? AND key = ? AND text = ? AND status = 'machine'",
                  (account["id"], db.now(), project, book_id, lang, piece, text))


# ---------- Prüfen, was die KI liefert ----------
def _numbers(text: str) -> Counter:
    """Zahlen ohne Trennzeichen: 1.000,5 und 1,000.5 sind dieselbe."""
    return Counter(re.sub(r"[.,]", "", n) for n in re.findall(r"\d+(?:[.,]\d+)*", text))


def _start(line: str) -> str:
    """Zeichen am Zeilenanfang, die mehr sind als Text: Überschrift, Liste, Kasten."""
    found = re.match(r"(#{1,6} |\s*[-*•] |\s*\d{1,4}[.)] |>\s*\[!\w+\]|> ?)", line)
    return found[1].strip() if found else ""


def problems(source: str, text: str) -> list[str]:
    """Was in der Übersetzung fehlt: Code, Linkziele, Zahlen, eine Verneinung. Leer heißt nicht, dass sie gut ist."""
    gone = [m for m in dict.fromkeys(re.findall(r"`[^`\n]+`", source)) if source.count(m) > text.count(m)]
    targets, there = Counter(m[2] for m in links.LINK.finditer(source)), Counter(m[2] for m in links.LINK.finditer(text))
    gone += list((targets - there))
    a, b = (links.LINK.sub(lambda m: m[1], re.sub(r"`[^`\n]+`", " ", x)) for x in (source, text))
    gone += list(_numbers(a) - _numbers(b))
    if (no := _NOT.search(a)) and not _NOT_THERE.search(b) and not _NOT.search(b):
        gone.append(no[0])
    return gone[:6]


def broken(source: str, text: str) -> bool:
    """Aufbau zerstört: andere Zeilenanfänge oder fremde Links. So eine Antwort kommt nicht ins Buch."""
    starts = lambda x: [s for line in x.split("\n") if (s := _start(line))]   # noqa: E731
    allowed = {m[2] for m in links.LINK.finditer(source)}
    return starts(source) != starts(text) or any(m[2] not in allowed for m in links.LINK.finditer(text)) or "```" in text or "\n\n" in text.strip()


def answer(text: str) -> dict[int, str]:
    return {int(n): t.strip() for n, t in re.findall(r'<stueck nr="(\d+)">\n?(.*?)\n?</stueck>', text, re.S)}


# ---------- Im Hintergrund ----------
def later(project: str) -> None:
    if project not in _running:
        _running[project] = task = asyncio.create_task(_work(project))
        task.add_done_callback(lambda _: _running.pop(project, None))


def waiting() -> list[str]:
    """Für alle Projekte, in denen etwas zu tun sein könnte."""
    with db.read() as c:
        found = [r["project"] for r in c.execute("SELECT DISTINCT l.project FROM book_languages l JOIN projects p ON p.id = l.project WHERE l.paused = 0 AND p.removed IS NULL")]
    return [*dict.fromkeys([*both_ways.waiting(), *found])]


def names(c, project: str, lang: str) -> dict[str, str]:
    """Feste Übersetzungen aus dem Begriffsmodell."""
    found = {}
    for r in c.execute("SELECT data FROM concepts WHERE project = ? AND sort = 'concept' AND confirmed = 1", (project,)):
        texts = json.loads(r["data"])["texts"]
        if lang in texts and texts[lang].get("name"):
            found[texts[languages.MAIN]["name"]] = texts[lang]["name"]
    return found


def _next(project: str) -> dict | None:
    with db.read() as c:
        for order in c.execute("SELECT * FROM book_languages WHERE project = ? AND paused = 0 ORDER BY at", (project,)).fetchall():
            if order["lang"] not in languages.OTHERS or order["book"] not in books.templates(c, project):
                continue
            now, rows = books.complete(c, project, order["book"]), _rows(c, project, order["book"], order["lang"])
            fresh = set() if order["urgent"] else {r["id"] for r in c.execute("SELECT id FROM topics WHERE project = ? AND at > ?", (project, db.now(seconds=-CALM)))}
            todo = pieces(now)
            used = {k for list_ in todo.values() for k in list_}
            unused = [r for k, r in rows.items() if k not in used and r["status"] != "failed"]
            title = {t["id"]: t["title"] for t in links.flat(now)}
            for topic_id, list_ in todo.items():
                left = {k: s for k, s in list_.items() if k not in rows} if topic_id not in fresh else {}
                if not left:
                    continue
                batch, size = [], 0
                for k, source in left.items():
                    if batch and (len(batch) >= BATCH or size + len(source) > CHARS):
                        break
                    batch.append({"key": k, "source": source, "old": _before(source, unused)})
                    size += len(source)
                return {"order": dict(order), "topic": topic_id, "batch": batch, "title": title.get(topic_id, now["title"]), "book": now["title"], "names": names(c, project, order["lang"])}
    return None


def _before(source: str, unused: list) -> dict | None:
    """Die Übersetzung, die zum vorigen Wortlaut gehörte."""
    if len(source) < 12:
        return None
    best = max(unused, key=lambda r: _like(r["source"], source), default=None)
    return {"source": best["source"], "text": best["text"], "checked": best["status"] == "checked"} if best and _like(best["source"], source) >= .6 else None


def _like(a: str, b: str) -> float:
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return m.ratio() if m.real_quick_ratio() >= .6 and m.quick_ratio() >= .6 else 0


async def _work(project: str) -> None:
    while change := await asyncio.to_thread(both_ways.next_rewrite, project):   # zuerst, was jemand am Englischen geändert hat
        try:
            await both_ways.rewrite(change)
        except LLM_ERRORS as exc:
            await asyncio.to_thread(_problem, change, llm.error_text(exc, llm.settings()))
            return
    while todo := await asyncio.to_thread(_next, project):
        try:
            found = await _translate(todo)
        except LLM_ERRORS as exc:
            await asyncio.to_thread(_problem, todo["order"], llm.error_text(exc, llm.settings()))
            return   # work.py versucht es wieder
        await asyncio.to_thread(_store, todo, found)
    await asyncio.to_thread(settled, project)


async def _ask(todo: dict, batch: list[dict]) -> dict[str, str]:
    said = await llm.ask("llm-translate", llm.translate_messages(todo["book"], todo["title"], todo["order"]["lang"], batch, fixed(batch, todo["names"])), llm.settings(), language=todo["order"]["lang"])
    found = answer(said["text"])
    return {b["key"]: found[n] for n, b in enumerate(batch, 1) if found.get(n)}


def fixed(batch: list[dict], names: dict[str, str]) -> dict[str, str]:
    text = "\n".join(b["source"] for b in batch).casefold()
    return {a: b for a, b in names.items() if a.casefold() in text}


async def _translate(todo: dict) -> dict[str, dict]:
    found = {b["key"]: {"text": todo["names"][b["source"]], "status": "machine", "note": "", "model": ""} for b in todo["batch"] if b["source"] in todo["names"]}
    left = [b for b in todo["batch"] if b["key"] not in found]
    for one in (False, True):   # was beim ersten Mal nicht stimmt, bekommt die KI noch einmal einzeln
        for batch in [[b] for b in left] if one else [left] if left else []:
            try:
                said = await _ask(todo, batch)
            except llm.LLMAnswerError:
                if one:
                    said = {}
                else:
                    continue
            for b in batch:
                text = said.get(b["key"], "")
                gone = problems(b["source"], text) if text else []
                if text and len(text) <= MOST and not broken(b["source"], text) and (one or not gone):
                    found[b["key"]] = {"text": text, "status": "machine", "note": "", "model": llm.settings().model}
                elif one:
                    found[b["key"]] = {"text": "", "status": "failed", "note": "Die KI hat keine brauchbare Übersetzung geliefert."}
        left = [b for b in left if b["key"] not in found]
    return found


def _problem(order: dict, text: str) -> None:
    with db.write() as c:
        c.execute("UPDATE book_languages SET problem = ? WHERE project = ? AND book = ? AND lang = ?", (text[:500], order["project"], order["book"], order["lang"]))


def _store(todo: dict, found: dict[str, dict]) -> None:
    order = todo["order"]
    where = (order["project"], order["book"], order["lang"])
    with db.write() as c:
        written = c.execute("SELECT who FROM topics WHERE project = ? AND id = ?", (order["project"], todo["topic"])).fetchone()
        for b in todo["batch"]:
            r = found[b["key"]]
            new = c.execute("INSERT OR IGNORE INTO translations (project, book, lang, key, source, text, status, note, old, who, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?)",
                      (*where, b["key"], b["source"], r["text"], r["status"], r["note"], db.dumps(b["old"]), db.now())).rowcount
            if new and r.get("model"):
                both_ways.note(c, order["project"], order["book"], todo["topic"], languages.MAIN, order["lang"], b["source"], r["text"], r["model"], written["who"] if written else order["who"])
        c.execute("UPDATE book_languages SET problem = '' WHERE project = ? AND book = ? AND lang = ?", where)


def settled(project: str) -> None:
    """Der Auftrag ist fertig. Ab jetzt warten Änderungen wieder, bis ihr Abschnitt ruht."""
    with db.write() as c:
        c.execute("UPDATE book_languages SET urgent = 0 WHERE project = ?", (project,))

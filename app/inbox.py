"""Eingang: Ergebnisse aus Besprechungen (von bloodhound) und wo sie die Dokumentation berühren.

bloodhound schickt einzelne Ergebnisse mit einem eigenen Schlüssel. Der darf nur einliefern und nichts lesen.
Zu jedem Ergebnis sucht conflicts.py im Hintergrund die betroffenen Stellen. Entscheiden tut immer eine Person: übernehmen, ändern, ablehnen.

Rechte: Den Eingang sieht, wer die vollständige Dokumentation bearbeiten darf, darin aber nur Stellen aus Büchern, die das Konto lesen darf.
Bestätigte Verweise sehen alle, die die Working Version des Buchs lesen. In Releases, Exporte und den Chat kommen sie nie:
Sie stehen in eigenen Tabellen, die books.py nicht kennt. tests/test_inbox.py prüft das.
"""
import asyncio
import difflib
import hashlib
import json
import logging
import re
import secrets

import auth
import book_template
import books
import conflicts
import database as db
import links
import llm
import style
import tables
from api.common import LLM_ERRORS

KINDS = {"decision": "Entscheidung", "requirement": "Anforderung", "risk": "Risiko", "assumption": "Annahme", "issue": "Problem"}
# Vorschlag, wohin ein Ergebnis gehört. Ein Risiko hat in der Gliederung keinen festen Platz
TARGETS = {"decision": "kern-entscheidungen", "requirement": "kern-stakeholder", "assumption": "kern-arch-ueberblick", "issue": "kern-problemloesung"}
MAX_TEXT = 200_000        # Zeichen je Abschnitt, wie in api/writing.py
MAX_WITHOUT_AI = 4        # so viele Stellen zeigt die App höchstens, wenn kein Modell sie geprüft hat
MAX_ENTRIES = 5000        # je Projekt
_running: dict[str, asyncio.Task] = {}   # Projekt -> laufende Suche
_log = logging.getLogger(__name__)


# ---------- Schlüssel ----------
def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def new_key(c, name: str, project: str) -> dict:
    """Den Schlüssel gibt es nur in dieser einen Antwort, gespeichert wird sein Hash."""
    books.project_row(c, project)
    key, key_id = "docsi_" + secrets.token_urlsafe(32), db.new_id()
    c.execute("INSERT INTO inbox_keys (id, name, hash, at) VALUES (?, ?, ?, ?)", (key_id, name, _hash(key), db.now()))
    c.execute("INSERT INTO inbox_senders (key, project) VALUES (?, ?)", (key_id, project))
    return {"id": key_id, "key": key}


def keys(c, project: str) -> list[dict]:
    rows = c.execute("SELECT id, name, at, EXISTS (SELECT 1 FROM inbox_senders WHERE key = id AND project = ?) AS here FROM inbox_keys ORDER BY at", (project,))
    return [{**dict(r), "here": bool(r["here"])} for r in rows]


def allow(c, key_id: str, project: str, on: bool) -> None:
    books.project_row(c, project)
    if not c.execute("SELECT 1 FROM inbox_keys WHERE id = ?", (key_id,)).fetchone():
        raise books.NotFound("Diesen Schlüssel gibt es nicht.")
    c.execute("INSERT OR IGNORE INTO inbox_senders (key, project) VALUES (?, ?)" if on else "DELETE FROM inbox_senders WHERE key = ? AND project = ?", (key_id, project))


def sender(authorization: str | None) -> dict:
    """Der Absender zu „Authorization: Bearer …“, mit den Projekten, in die er einliefern darf."""
    scheme, _, key = (authorization or "").partition(" ")
    with db.read() as c:
        row = c.execute("SELECT id, name FROM inbox_keys WHERE hash = ?", (_hash(key.strip()),)).fetchone() if scheme.lower() == "bearer" else None
        if not row:
            raise auth.AuthError("Der Schlüssel fehlt oder gilt nicht.")
        return {**dict(row), "projects": [dict(r) for r in c.execute(
            "SELECT p.id, p.name FROM inbox_senders s JOIN projects p ON p.id = s.project WHERE s.key = ? ORDER BY p.name COLLATE NOCASE", (row["id"],))]}


# ---------- Einliefern ----------
FIELDS = ("term", "text", "quote", "topic", "date", "warning")


def receive(c, project: str, meeting: dict, items: list[dict], current: list[str]) -> dict:
    """Ergebnisse einer Besprechung aufnehmen: {new, changed, same}. Dasselbe noch einmal zu schicken ändert nichts.

    bloodhound leitet die Kennung eines Ergebnisses aus seinem Text ab, eine neue Fassung hat also eine neue Kennung. Als Vorgänger gilt
    ein Ergebnis derselben Besprechung, das es dort nicht mehr gibt (current) und das denselben Wortlaut oder fast denselben Text hat.
    """
    known = {r["ext"]: dict(r) for r in c.execute("SELECT * FROM inbox WHERE project = ? AND source = ?", (project, meeting["source"]))}
    count = {"new": 0, "changed": 0, "same": 0}
    room = MAX_ENTRIES - c.execute("SELECT COUNT(*) FROM inbox WHERE project = ?", (project,)).fetchone()[0]
    for item in items:
        value = {k: item[k] for k in FIELDS} | {"meeting": meeting["title"]}
        old = known.get(item["id"]) or _former(item, [k for e, k in known.items() if e not in current and e not in {i["id"] for i in items}])
        if not old:
            if count["new"] >= room:
                raise books.Conflict(f"Der Eingang ist voll. Mehr als {MAX_ENTRIES} Ergebnisse je Projekt gehen nicht.")
            c.execute("INSERT INTO inbox (id, project, source, ext, term, text, quote, topic, date, meeting, warning, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (db.new_id(), project, meeting["source"], item["id"], *(value[k] for k in ("term", "text", "quote", "topic", "date", "meeting", "warning")), db.now()))
            count["new"] += 1
            continue
        known.pop(old["ext"])
        c.execute("UPDATE inbox SET ext = ? WHERE id = ?", (item["id"], old["id"]))
        before = json.loads(old["news"]) if old["news"] else old
        if all(before[k] == v for k, v in value.items()):
            count["same"] += 1
            continue
        count["changed"] += 1
        if old["status"] == "open":
            _rewrite(c, old, value)
        elif old["status"] == "done" and value["text"] != old["text"]:   # Entschiedenes überschreibt niemand, es gibt nur einen Hinweis
            c.execute("UPDATE inbox SET news = ? WHERE id = ?", (db.dumps(value), old["id"]))
    return count


def _former(item: dict, gone: list[dict]) -> dict | None:
    flat = lambda s: " ".join(s.lower().split())   # noqa: E731
    best, near = None, 0.0
    for old in gone:
        if old["term"] == item["term"]:
            like = difflib.SequenceMatcher(None, flat(old["text"]), flat(item["text"]), autojunk=False).ratio()
            if like > near and (like >= .75 or item["quote"] and flat(old["quote"]) == flat(item["quote"])):
                best, near = old, like
    return best


def _rewrite(c, old: dict, value: dict) -> None:
    """Neue Fassung eines Ergebnisses. Neu gesucht wird nur, wenn sich die Aussage geändert hat. Bestätigte Verweise bleiben."""
    c.execute(f"UPDATE inbox SET {', '.join(f'{k} = ?' for k in value)}, news = NULL WHERE id = ?", (*value.values(), old["id"]))
    if any(value[k] != old[k] for k in ("term", "text", "quote")):
        search_again(c, old["id"])


def search_again(c, entry: str) -> None:
    c.execute("DELETE FROM inbox_spots WHERE entry = ? AND status = 'found'", (entry,))
    c.execute("UPDATE inbox SET search = 'waiting', note = '' WHERE id = ?", (entry,))


# ---------- Suchen im Hintergrund ----------
def search_later(project: str) -> None:
    """Startet die Suche, wenn noch keine läuft. Bricht sie ab, geht es beim nächsten Öffnen des Eingangs weiter."""
    if project not in _running:
        _running[project] = task = asyncio.create_task(_search(project))
        task.add_done_callback(lambda _: _running.pop(project, None))


def _next(project: str) -> tuple[dict, list[dict], set] | None:
    order = " ".join(f"WHEN '{k}' THEN {n}" for n, k in enumerate(KINDS))
    with db.read() as c:
        row = c.execute(f"SELECT * FROM inbox WHERE project = ? AND search = 'waiting' AND status = 'open' ORDER BY CASE term {order} END, at LIMIT 1", (project,)).fetchone()
        if not row:
            return None
        spots = [{**s, "book": b} for b in books.templates(c) for s in conflicts.passages(books.working(c, project, b))]
        decided = {(r["topic"], r["text"]) for r in c.execute("SELECT topic, text FROM inbox_spots WHERE entry = ?", (row["id"],))}
    return dict(row), spots, decided


async def _search(project: str) -> None:
    broken = ""
    while todo := await asyncio.to_thread(_next, project):
        entry, spots, decided = todo
        try:
            found, state, note, off = await _look(entry, spots, broken)
        except Exception:   # Ein Ergebnis darf die übrigen nicht aufhalten
            _log.exception("Suche nach betroffenen Stellen fehlgeschlagen")
            found, state, note, off = [], "failed", "Die Suche ist fehlgeschlagen.", broken
        broken = off
        await asyncio.to_thread(_store, entry, [s for s in found if (s["topic"], s["text"]) not in decided], state, note)


PARTLY = "Einen Teil der Stellen hat die KI nicht geprüft. Mit „Neu suchen“ versucht sie es noch einmal."


async def _look(entry: dict, spots: list[dict], broken: str) -> tuple[list[dict], str, str, str]:
    """(Stellen, Stand der Suche, Hinweis, warum die KI ausfällt). Ohne KI gibt es nur Stellen mit denselben Worten und kein Urteil."""
    says = {"kind": KINDS[entry["term"]], "text": entry["text"], "quote": entry["quote"]}
    near = await conflicts.candidates(says, spots)
    note = broken   # Hat die KI eben nicht geantwortet, wartet nicht jedes weitere Ergebnis noch einmal auf sie
    if near and not broken:
        found, missed = [], near
        for book in dict.fromkeys(s["book"] for s in near):   # ein Aufruf je Buch, das Buch ist die Rollengrenze
            try:
                found += await conflicts.judge(says, [s for s in near if s["book"] == book])
                missed = [s for s in missed if s["book"] != book]
            except LLM_ERRORS as exc:
                note = llm.error_text(exc, llm.settings())
                if not isinstance(exc, llm.LLMAnswerError):   # eine unverständliche Antwort sagt nichts über die nächste
                    broken = note
                    break
        if len(missed) < len(near):
            return found + conflicts.also(found, spots) + _unjudged(missed), "judged", PARTLY if missed else "", broken
    return _unjudged(near), "words" if near else "judged", note if near else "", broken


def _unjudged(spots: list[dict]) -> list[dict]:
    return [{**s, "verdict": "related", "sure": False, "reason": "", "suggestion": "", "old": "", "new": ""} for s in spots if s["clear"]][:MAX_WITHOUT_AI]


def _store(entry: dict, found: list[dict], state: str, note: str) -> None:
    with db.write() as c:
        now = c.execute("SELECT text, quote, status, search FROM inbox WHERE id = ?", (entry["id"],)).fetchone()
        if not now or (now["text"], now["quote"], now["search"]) != (entry["text"], entry["quote"], "waiting"):
            return   # inzwischen gelöscht oder geändert, dann kommt es noch einmal dran
        c.execute("UPDATE inbox SET search = ?, note = ? WHERE id = ?", (state, note[:500], entry["id"]))
        for s in found:
            _spot(c, entry["id"], s, "found", None)


def _spot(c, entry: str, s: dict, status: str, who: str | None) -> str:
    spot_id = db.new_id()
    c.execute("INSERT INTO inbox_spots (id, entry, book, topic, kind, text, verdict, sure, reason, suggestion, old, new, status, who, at) "
              "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
              (spot_id, entry, s["book"], s["topic"], s["kind"], s["text"], s["verdict"], int(s["sure"]), s["reason"], s["suggestion"], s["old"], s["new"], status, who, db.now()))
    return spot_id


# ---------- Lesen ----------
def may_open(c, account: dict, project: str) -> bool:
    return books.levels(c, account, project).get(book_template.CORE_ID, 0) >= books.EDIT


def _open(c, account: dict, project: str) -> None:
    books.require(c, account, project, book_template.CORE_ID, books.EDIT)
    books.project_row(c, project)


class _Texts:
    """Die Stellen der Bücher, die ein Konto lesen darf. Damit zeigt der Eingang nur, was noch genau so dasteht."""

    def __init__(self, c, account: dict, project: str):
        self.levels = {b: n for b, n in books.levels(c, account, project).items() if n >= books.COMMENT}
        self.spots, self.topics = {}, {}
        for book_id, template in books.templates(c).items():
            if book_id in self.levels:
                book = books.working(c, project, book_id)
                self.topics |= {t["id"]: {"nr": t["nr"], "title": t["title"], "book": template["title"]} for t in links.flat(book)}
                self.spots |= {(s["topic"], s["text"]): s for s in conflicts.passages(book)}

    def show(self, row) -> dict | None:
        """None: Das Konto darf das Buch nicht lesen, oder den Abschnitt gibt es nicht mehr."""
        if row["book"] not in self.levels or row["topic"] not in self.topics:
            return None
        now = self.spots.get((row["topic"], row["text"]))
        return {**{k: row[k] for k in ("id", "topic", "kind", "text", "verdict", "reason", "suggestion", "status")}, "sure": bool(row["sure"]), "gone": now is None,
                "about": now["about"] if now else "", "can": self.levels[row["book"]] >= books.EDIT, "lost": conflicts.lost(dict(row)), **self.topics[row["topic"]]}


def read(c, account: dict, project: str) -> dict:
    """Alles für die Seite „Eingang“."""
    _open(c, account, project)
    texts, spots = _Texts(c, account, project), {}
    for row in c.execute("SELECT s.* FROM inbox_spots s JOIN inbox i ON i.id = s.entry WHERE i.project = ? AND s.status != 'dropped' ORDER BY s.at, s.rowid", (project,)):
        shown = texts.show(row)
        if shown and not (shown["gone"] and row["status"] == "found"):   # geänderte Stellen stimmen nicht mehr, „Neu suchen“ findet sie wieder
            spots.setdefault(row["entry"], []).append(shown)
    entries = []
    for row in c.execute("SELECT * FROM inbox WHERE project = ? ORDER BY date DESC, meeting, rowid", (project,)):
        mine = spots.get(row["id"], [])
        kind = next((k for k in ("conflict", "related", "known") if any(s["verdict"] == k and s["status"] == "found" for s in mine)), "new")
        entries.append({**{k: row[k] for k in ("id", "source", "term", "text", "quote", "topic", "date", "meeting", "warning", "status", "search", "note")},
                        "kind": kind, "news": json.loads(row["news"])["text"] if row["news"] else "", "target": TARGETS.get(row["term"], ""), "spots": mine})
    return {"entries": entries, "topics": [{"id": i, **t} for i, t in texts.topics.items() if texts.levels[books.book_of_topic(c, i)] >= books.EDIT],
            "keys": keys(c, project) if account["admin"] else None}


def references(c, account: dict, project: str) -> dict:
    """Verweise für die Working Version. Unbestätigte sieht nur, wer den Eingang öffnen darf."""
    books.project_row(c, project)
    levels = books.levels(c, account, project)
    if not levels:
        raise books.NotFound("Projekt nicht gefunden.")
    inside = may_open(c, account, project)
    rows = c.execute("SELECT s.id, s.book, s.topic, s.kind, s.text, s.verdict, s.sure, s.status, i.id AS entry, i.term, i.text AS says, i.meeting, i.date FROM inbox_spots s "
                     "JOIN inbox i ON i.id = s.entry WHERE i.project = ? AND (s.status = 'confirmed' OR s.status = 'found' AND s.verdict = 'conflict' AND i.status = 'open') "
                     "ORDER BY i.date DESC, s.rowid", (project,))
    refs = [{**{k: r[k] for k in ("id", "topic", "kind", "text", "status", "entry", "term", "says", "meeting", "date")}, "sure": bool(r["sure"]), "can": levels[r["book"]] >= books.EDIT}
            for r in rows if levels.get(r["book"], 0) >= books.COMMENT and (r["status"] == "confirmed" or inside)]
    count = c.execute("SELECT COUNT(*) AS every, COALESCE(SUM(status = 'open'), 0) AS open FROM inbox WHERE project = ?", (project,)).fetchone()
    return {"refs": refs, "inbox": {**dict(count), "use": bool(count["every"] or c.execute("SELECT 1 FROM inbox_senders WHERE project = ?", (project,)).fetchone())} if inside else None}


# ---------- Entscheiden ----------
def _entry(c, account: dict, project: str, entry: str) -> dict:
    _open(c, account, project)
    row = c.execute("SELECT * FROM inbox WHERE project = ? AND id = ?", (project, entry)).fetchone()
    if not row:
        raise books.NotFound("Dieses Ergebnis gibt es nicht mehr.")
    return dict(row)


def decide(c, account: dict, project: str, entry: str, status: str) -> None:
    _entry(c, account, project, entry)
    c.execute("UPDATE inbox SET status = ?, who = ? WHERE id = ?", (status, account["id"], entry))


def news(c, account: dict, project: str, entry: str, use: bool) -> None:
    """Eine erledigte Aussage hat sich in bloodhound geändert: mit der neuen Fassung wieder öffnen oder den Hinweis schließen."""
    row = _entry(c, account, project, entry)
    if row["news"] and use:
        _rewrite(c, row, json.loads(row["news"]))
        c.execute("UPDATE inbox SET status = 'open' WHERE id = ?", (entry,))
    elif row["news"]:   # gemerkt bleibt die neue Fassung trotzdem, sonst käme derselbe Hinweis bei jeder Übertragung wieder
        value = json.loads(row["news"])
        c.execute(f"UPDATE inbox SET {', '.join(f'{k} = ?' for k in value)}, news = NULL WHERE id = ?", (*value.values(), entry))


def _save(c, account: dict, project: str, topic: str, change) -> None:
    """Einen Abschnitt lesen, ändern und speichern, in einem Schritt. change(text, tables) liefert beides neu."""
    row = c.execute("SELECT title, text, tables, rev FROM topics WHERE project = ? AND id = ?", (project, topic)).fetchone()
    now = dict(row) if row else {"title": "", "text": "", "tables": "[]", "rev": 0}
    text, own = change(now["text"], json.loads(now["tables"]))
    if len(text) > MAX_TEXT:
        raise books.Conflict("Der Abschnitt wäre damit zu lang.")
    books.save_topic(c, account, project, topic, now["title"], text, own, now["rev"])


def take(c, account: dict, project: str, entry: str, topic: str, text: str) -> None:
    """Als neuen Absatz ans Ende eines Abschnitts. Der Verweis auf die Besprechung steht daneben, nicht im Text."""
    _entry(c, account, project, entry)
    book = books.book_of_topic(c, topic)
    parts = tables.paragraphs(text)
    _save(c, account, project, topic, lambda now, own: ("\n\n".join([now.rstrip(), *parts]).strip(), own))
    code = parts[0].lstrip().startswith(("```", "~~~"))
    _spot(c, entry, {"book": book, "topic": topic, "kind": "code" if code else "text", "text": parts[0], "verdict": "source", "sure": True, "reason": "", "suggestion": "", "old": "", "new": ""},
          "confirmed", account["id"])
    c.execute("UPDATE inbox SET status = 'done', who = ? WHERE id = ?", (account["id"], entry))


def _found(c, account: dict, project: str, spot: str, level: int) -> dict:
    row = c.execute("SELECT s.* FROM inbox_spots s JOIN inbox i ON i.id = s.entry WHERE i.project = ? AND s.id = ?", (project, spot)).fetchone()
    if not row:
        raise books.NotFound("Diese Stelle gibt es nicht mehr.")
    books.require(c, account, project, row["book"], level)
    if row["status"] != "confirmed":
        _open(c, account, project)
    return dict(row)


def mark(c, account: dict, project: str, spot: str, status: str) -> None:
    """Verweis an der Stelle setzen (confirmed) oder entfernen (dropped)."""
    _found(c, account, project, spot, books.EDIT)
    c.execute("UPDATE inbox_spots SET status = ?, who = ?, at = ? WHERE id = ?", (status, account["id"], db.now(), spot))


def apply(c, account: dict, project: str, spot: str, text: str) -> None:
    """Den Änderungsvorschlag einsetzen. Nur, wenn die Stelle noch genau einmal so dasteht."""
    row = _found(c, account, project, spot, books.EDIT)
    gone = books.Conflict("Diese Stelle hat sich inzwischen geändert oder steht mehrfach da. Bitte dort von Hand ändern.")

    def change(now: str, own: list[dict]) -> tuple[str, list[dict]]:
        nonlocal text
        if row["kind"] == "table":
            hits = [r for t in own for r in t["rows"][t["head"]:] if conflicts.line(r) == row["text"]]
            if len(hits) != 1 or not row["old"]:
                raise gone
            for cell in filter(None, hits[0]):
                cell["t"] = conflicts.swap(cell["t"], row["old"], row["new"])
            text = conflicts.line(hits[0])
            return now, own
        parts = tables.paragraphs(now)
        if parts.count(row["text"]) != 1:
            raise gone
        text = "\n".join(line for line in text.strip().split("\n") if line.strip() or row["kind"] == "code")   # bleibt ein Absatz
        return "\n\n".join(text if p == row["text"] else p for p in parts), own
    _save(c, account, project, row["topic"], change)
    c.execute("UPDATE inbox_spots SET text = ?, status = 'confirmed', verdict = 'changed', reason = '', suggestion = '', old = '', new = '', who = ?, at = ? WHERE id = ?", (text, account["id"], db.now(), spot))


# ---------- Formulieren ----------
async def wording(account: dict, project: str, entry: str, topic: str) -> dict:
    """Das große Modell schreibt das Ergebnis als Satz für die Dokumentation: {text, lost}. Gespeichert wird nichts."""
    def collect():
        with db.read() as c:
            row, book = _entry(c, account, project, entry), books.book_of_topic(c, topic)
            books.require(c, account, project, book, books.EDIT)
            here = next(t for t in links.flat(books.working(c, project, book)) if t["id"] == topic)
            return row, here, list(books.terms(c, project).values())
    row, here, terms = await asyncio.to_thread(collect)
    answer = await llm.ask("llm-word-result", llm.result_messages(KINDS[row["term"]], row["text"], row["quote"], here, style.limit(here["type"]), terms), llm.settings(), topic=topic)
    text = links.LINK.sub(lambda m: m[1], re.sub(r"^\s*<ergebnis>\s*|\s*</ergebnis>\s*$", "", answer["text"])).strip()
    return {"text": text[:5000], "lost": style.lost(row["text"], text)}

"""Schreibhilfe: findet Absätze, die im selben Buch schon stehen, und Begriffe, die ein anderer Abschnitt erklärt.

Dazu kommen die Hinweise auf unklare Sprache aus style.py. Verglichen wird auf zwei Wegen. Der Vergleich der Wörter geht immer. Der Vergleich nach Bedeutung braucht ein kleines
Embedding-Modell auf dem KI-Server (LLM_EMBED_MODEL). Fehlt es, bleibt es beim ersten.
Alles hier schlägt nur vor. Geändert wird nichts, und verglichen wird nur innerhalb eines Buchs.
"""
import array
import asyncio
import difflib
import hashlib
import json
import logging
import math
import re
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

import books
import database as db
import links
import llm
import style
import tables

MIN_CHARS = 40            # kürzere Absätze ähneln sich zu oft zufällig
MAX_DOUBLE, MAX_LINKS, MAX_STYLE = 4, 3, 3   # wenige gute Hinweise je Abschnitt
# Ab hier gelten zwei Absätze als doppelt. Eingestellt an similar_examples.json, tests/test_similar.py prüft es
SAME_WORDS = .7
MIN_FOUND = .6            # so viele der doppelten Beispiele muss ein Embedding-Modell erkennen, sonst zählt es nicht
INDEX_DELAY = 5           # Sekunden nach dem Speichern, damit schnelles Tippen nicht jedes Mal rechnet
EXAMPLES = json.loads((Path(__file__).parent / "similar_examples.json").read_text(encoding="utf-8"))

_FILLER = set("""der die das den dem des ein eine einen einem einer eines und oder aber auch ist sind war wird werden wurde wurden hat haben
kann können muss müssen soll sollte darf dürfen man sie er es ihr ihre ihnen sich nicht nur noch in im an am auf aus bei beim mit von vom zu
zum zur für über unter nach vor um als wie wenn weil damit dann danach so dort hier diese dieser dieses alle allen jede jeder jedes sowie the
a an and or is are be been was to of on at by for from with if it its this that all can until they""".split())
_CODE = re.compile(r"\s*(`{3,}|~{3,})")
_HEADING = re.compile(r"#{1,6} ")
_log = logging.getLogger(__name__)


# ---------- Absätze ----------
def readable(paragraph: str) -> str:
    """Absatz ohne Auszeichnung: nur, was man liest."""
    text = links.LINK.sub(lambda m: m[1], paragraph)
    text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", text, flags=re.M)
    return re.sub(r"\s+", " ", re.sub(r"\*\*|`", "", text)).strip()


def _prose(text: str) -> list[str]:
    """Absätze ohne Code, Zwischenüberschriften und Platzhalter für Tabellen."""
    return [p for p in tables.words({"text": text}) if not _CODE.match(p) and not _HEADING.match(p)]


def _comparable(text: str) -> list[tuple[str, str]]:
    """(Absatz, lesbarer Text) für alle Absätze, die lang genug zum Vergleichen sind."""
    return [(p, r) for p in _prose(text) if len(r := readable(p)) >= MIN_CHARS]


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:32]


# ---------- Vergleich der Wörter ----------
@lru_cache(20_000)
def _pieces(text: str) -> frozenset[str]:
    """Wortstücke aus je drei Zeichen. So zählen auch verschiedene Beugungen eines Worts als ähnlich."""
    words = (f" {w} " for w in re.findall(r"[\w.-]*\w", text.lower()) if w not in _FILLER)
    return frozenset(w[i:i + 3] for w in words for i in range(len(w) - 2))


def same_words(a: str, b: str) -> float:
    x, y = _pieces(a), _pieces(b)
    return len(x & y) / math.sqrt(len(x) * len(y)) if x and y else 0.0


def parallel(a: str, b: str) -> bool:
    """Gleich gebaute Sätze über Verschiedenes, zum Beispiel über zwei Felder oder zwei Schnittstellen. Das ist nicht doppelt."""
    x, y = re.findall(r"[\w.-]*\w", a), re.findall(r"[\w.-]*\w", b)
    moves = difflib.SequenceMatcher(None, x, y, autojunk=False)
    if moves.ratio() < .6:
        return False
    def names(words: list[str], other: str) -> bool:   # Hauptwort, das im anderen Absatz gar nicht vorkommt
        return any(w[0].isupper() and w.lower() not in _FILLER and w[:5].lower() not in other.lower() for w in words)
    swapped = sum(tag == "replace" and names(x[i:j], b) and names(y[k:n], a) for tag, i, j, k, n in moves.get_opcodes())
    return swapped * 14 >= min(len(x), len(y))


# ---------- Vergleich nach Bedeutung ----------
_memory: OrderedDict[tuple[str, str], array.array] = OrderedDict()   # (Modell, Hash) -> Vektor der Länge 1
_limits: dict[str, float | None] = {}   # Modell -> Schwelle, None = trennt Doppeltes nicht gut genug von Verwandtem
_waiting: dict[str, asyncio.Task] = {}  # Projekt -> geplante Aktualisierung


def _remember(model: str, key: str, vector: array.array) -> None:
    _memory[model, key] = vector
    _memory.move_to_end((model, key))
    while len(_memory) > 5000:
        _memory.popitem(last=False)


async def _vectors(texts: dict[str, str]) -> dict[str, array.array]:
    """Hash -> Vektor. Rechnet nur, was noch nicht im Speicher liegt. Wirft llm.EmbedError."""
    model = llm.embed_model()
    missing = {k: t for k, t in texts.items() if (model, k) not in _memory}
    if missing:
        for key, vector in zip(missing, await llm.embed(list(missing.values()))):
            length = math.sqrt(math.sumprod(vector, vector)) or 1.0
            _remember(model, key, array.array("f", (v / length for v in vector)))
    return {k: _memory[model, k] for k in texts if (model, k) in _memory}


async def _limit() -> float | None:
    """Schwelle für dieses Modell. Jedes Modell verteilt seine Werte anders, deshalb misst die App sie an den Beispielen."""
    model = llm.embed_model()
    if model not in _limits:
        pairs = [p for kind in EXAMPLES.values() for p in kind]
        found = await _vectors({_hash(t): t for p in pairs for t in p})
        score = {k: [math.sumprod(found[_hash(a)], found[_hash(b)]) for a, b in EXAMPLES[k]] for k in EXAMPLES}
        limit = max(score["verwandt"]) + .01
        good = sum(s >= limit for s in score["doppelt"]) >= MIN_FOUND * len(score["doppelt"])
        _limits[model] = limit if good else None
        if not good:
            _log.warning("Das Embedding-Modell %s unterscheidet Doppeltes nicht gut genug. Die Schreibhilfe vergleicht nur Wörter.", model)
    return _limits[model]


async def status() -> str:
    """Für die Seite Projekte: ok, weak (Modell trennt zu schlecht), off, missing oder error."""
    found = await llm.embed_check()
    try:
        return "weak" if found == "ok" and await _limit() is None else found
    except llm.EmbedError:
        return "error"


def _stored(c, project: str, model: str) -> dict[str, array.array]:
    rows = c.execute("SELECT hash, data FROM vectors WHERE project = ? AND model = ?", (project, model))
    return {r["hash"]: array.array("f", r["data"]) for r in rows}


async def index(project: str) -> None:
    """Vektoren aller Absätze eines Projekts auf den Stand der Texte bringen. Zugriff darauf hat nur diese Datei."""
    model = llm.embed_model()

    def look():
        with db.read() as c:
            texts = [r["text"] for r in c.execute("SELECT text FROM topics WHERE project = ?", (project,))]
            return {_hash(r): r for t in texts for _, r in _comparable(t)}, {r["hash"] for r in c.execute(
                "SELECT hash FROM vectors WHERE project = ? AND model = ?", (project, model))}

    def store(new: dict, wanted: set):
        with db.write() as c:
            if not c.execute("SELECT 1 FROM projects WHERE id = ?", (project,)).fetchone():
                return
            old = {r["hash"] for r in c.execute("SELECT DISTINCT hash FROM vectors WHERE project = ?", (project,))} - wanted
            c.executemany("DELETE FROM vectors WHERE project = ? AND hash = ?", [(project, h) for h in old])
            c.executemany("INSERT OR REPLACE INTO vectors (project, model, hash, data) VALUES (?, ?, ?, ?)",
                          [(project, model, h, v.tobytes()) for h, v in new.items()])

    texts, have = await asyncio.to_thread(look)
    missing = [h for h in texts if h not in have]
    for start in range(0, len(missing), 64):   # in Stücken, damit bei einem Abbruch nicht alles verloren ist
        part = await _vectors({h: texts[h] for h in missing[start:start + 64]})
        await asyncio.to_thread(store, part, set(texts))
    if have - set(texts):
        await asyncio.to_thread(store, {}, set(texts))


def index_later(project: str) -> None:
    """Im Hintergrund, kurz nach dem Speichern. Mehrere Änderungen hintereinander zählen als eine."""
    if project in _waiting or not llm.embed_ready():
        return

    async def run():
        await asyncio.sleep(INDEX_DELAY)
        _waiting.pop(project, None)
        try:
            await index(project)
        except llm.EmbedError:
            pass   # steht im Status auf der Seite Projekte, die Schreibhilfe vergleicht solange Wörter
        except Exception:
            _log.exception("Vektoren konnten nicht aktualisiert werden")
    _waiting[project] = asyncio.create_task(run())


# ---------- Links ----------
# Überschriften, die keinen Begriff nennen, nach dem jemand suchen würde
_GENERIC = {"Sicht", "Überblick", "Abgrenzung", "Begründungen", "Einleitung", "Grundlagen", "Anleitungen", "Referenz", "Befehle", "Häufige Fragen",
            "Allgemeines", "Hinweise", "Beispiel", "Beispiele", "Übersicht", "Ihre Anliegen", "Beziehungen", "Installation"}
# Die Überschriften der Vorlage sind teils englisch, geschrieben wird meist deutsch
_ALSO = {"Backup": ["Datensicherung"], "Monitoring": ["Überwachung"], "Logging": ["Protokollierung"], "Configuration": ["Konfiguration"],
         "Troubleshooting": ["Fehlersuche"], "Updates": ["Aktualisierung"]}


def _terms(topic: dict) -> set[str]:
    """Begriffe, die dieser Abschnitt erklärt: aus der Überschrift und aus Absätzen, die mit **Begriff** beginnen."""
    parts = [p.strip() for p in re.split(r"\bund\b|\band\b|[&/:,]", topic["title"])]
    found = {t for p in parts if len(p) >= 4 and p[0].isupper() and p not in _GENERIC for t in [p, *_ALSO.get(p, [])]}
    defined = re.findall(r"^\s*(?:[-*+]\s+)?\*\*([^*\n]{4,40}?):?\*\*\s*(?=[:–-]|ist\b|sind\b|bezeichnet\b|bedeutet\b)", topic["text"], re.M)
    return found | {t.strip() for t in defined if t[0].isupper() and t.strip() not in _GENERIC}


def _link_hints(topics: list[dict], here: dict, text: str) -> list[dict]:
    linked = {m[2][1:] for m in links.LINK.finditer(text) if m[2][0] == "#"}
    known: dict[str, list[dict]] = {}
    for t in topics:
        if t["id"] != here["id"] and (t["text"].strip() or t.get("tables")):
            for term in _terms(t):
                known.setdefault(term, []).append(t)
    own = _terms(here)
    hints, done = [], set(linked)
    for p in _prose(text):
        # Links und Code gleich lang überdecken, damit die Stellen stimmen
        clear = re.sub(r"`[^`\n]*`|https?://\S+", lambda m: "\0" * len(m[0]), links.LINK.sub(lambda m: "\0" * len(m[0]), p))
        for term, targets in known.items():
            if len(targets) > 1 or term in own or targets[0]["id"] in done:   # mehrdeutig, hier selbst erklärt oder schon verlinkt
                continue
            found = re.search(style.word_pattern(term), clear)
            if found:
                done.add(targets[0]["id"])
                hints.append({"kind": "link", "own": p, "word": found[0], "before": p[max(0, found.start() - 30):found.start()],
                              "key": _hash(f"link {targets[0]['id']}"), **_target(targets[0])})
    return hints


def _style_hints(here: dict, text: str, terms: list[dict]) -> list[dict]:
    """Absätze, die sich klarer schreiben lassen. Die auffälligsten zuerst."""
    found = [{"kind": "style", "own": p, "notes": n, "key": _hash(f"style {p}"), **_target(here)}
             for p in dict.fromkeys(_prose(text)) if (n := style.notes(p, here["type"], terms))]
    return sorted(found, key=lambda h: -len(h["notes"]))


def _target(topic: dict) -> dict:
    return {k: topic[k] for k in ("id", "nr", "title")}


# ---------- Hinweise zu einem Abschnitt ----------
async def hints(account: dict, project: str, topic: str, text: str) -> dict:
    """Hinweise zu einem noch nicht gespeicherten Text. Gelesen wird nur das Buch, zu dem der Abschnitt gehört."""
    model = llm.embed_model() if llm.embed_ready() else ""

    def collect():
        with db.read() as c:
            book_id = books.book_of_topic(c, topic)
            books.require(c, account, project, book_id, books.EDIT)
            books.project_row(c, project)
            hidden = {r["key"] for r in c.execute("SELECT key FROM hidden_hints WHERE project = ? AND account = ? AND topic = ?",
                                                  (project, account["id"], topic))}
            return links.flat(books.working(c, project, book_id)), hidden, _stored(c, project, model) if model else {}, \
                list(books.terms(c, project).values())
    topics, hidden, vectors, terms = await asyncio.to_thread(collect)
    here = next(t for t in topics if t["id"] == topic)
    own = _comparable(text)
    limit = None
    if model and own:
        try:
            limit = await _limit()
            if limit is not None:
                vectors |= await _vectors({_hash(r): r for _, r in own})
        except llm.EmbedError:
            limit = None

    def compare():
        others = [(t, p, r) for t in topics if t["id"] != topic for p, r in _comparable(t["text"])]
        if limit is not None and any(_hash(r) not in vectors for _, _, r in others):
            missing.append(True)
        found = []
        for n, (p, r) in enumerate(own):
            best = None
            for t, _, other in [*others, *((here, q, s) for q, s in own[:n])]:
                words = same_words(r, other)
                score = words if words >= SAME_WORDS else 0
                a, b = vectors.get(_hash(r)), vectors.get(_hash(other))
                if limit is not None and a and b and len(a) == len(b) and (near := math.sumprod(a, b)) >= limit:
                    score = max(score, near)
                if score and (not best or score > best[0]) and not parallel(r, other):
                    best = score, t, other
            if best:
                score, t, other = best
                found.append((score, {"kind": "double", "own": p, "other": other, "key": _key(t, other), **_target(t)}))
        return found, _link_hints(topics, here, text), _style_hints(here, text, terms)
    missing: list[bool] = []
    double, link, clear = await asyncio.to_thread(compare)
    if missing:
        index_later(project)
    shown = [h for _, h in sorted(double, key=lambda x: -x[0]) if h["key"] not in hidden][:MAX_DOUBLE]
    taken = {h["own"] for h in shown}   # was ohnehin doppelt ist, braucht keinen zweiten Hinweis
    shown += [h for h in link if h["key"] not in hidden and h["own"] not in taken][:MAX_LINKS]
    shown += [h for h in clear if h["key"] not in hidden and h["own"] not in taken][:MAX_STYLE]
    count = sum(h["key"] in hidden for h in [*(h for _, h in double), *link, *clear])
    return {"hints": sorted(shown, key=lambda h: text.find(h["own"])), "hidden": count}


async def check(account: dict, project: str, topic: str, text: str, own: str, key: str) -> dict:
    """Das große Modell beurteilt einen Hinweis: {verdict, reason, text, lost}. Den anderen Absatz sucht der Server selbst im Buch."""
    def collect():
        with db.read() as c:
            book_id = books.book_of_topic(c, topic)
            books.require(c, account, project, book_id, books.EDIT)
            books.project_row(c, project)
            topics = links.flat(books.working(c, project, book_id))
        here = next(t for t in topics if t["id"] == topic)
        for t in topics:
            for p, r in _comparable(text if t is here else t["text"]):
                if _key(t, r) == key:
                    return here, t, p
        raise books.NotFound("Der andere Absatz hat sich inzwischen geändert.")
    here, target, other = await asyncio.to_thread(collect)
    answer = await llm.ask("llm-check-hint", llm.hint_messages(own, other, target, here), llm.settings(), topic=topic)
    return _verdict(answer["text"], own, other, target)


VERDICTS = {"doppelt": "double", "verwandt": "related", "widerspruch": "conflict"}


def _verdict(answer: str, own: str, other: str, target: dict) -> dict:
    """Antwort des Modells prüfen. Links gibt es nur auf Ziele, die schon da waren oder die wir vorgegeben haben."""
    try:
        found = json.loads(answer[answer.index("{"):answer.rindex("}") + 1])
        kind, reason, text = VERDICTS[found["urteil"].strip().lower()], str(found.get("grund") or "").strip(), str(found.get("vorschlag") or "").strip()
    except (ValueError, KeyError, TypeError, AttributeError):
        raise llm.LLMAnswerError("Die Antwort war nicht verständlich. Bitte noch einmal versuchen.") from None
    allowed = {f"#{target['id']}", *(m[2] for m in links.LINK.finditer(own))}
    text = links.LINK.sub(lambda m: m[0] if m[2] in allowed else m[1], text) if kind == "double" else ""
    return {"verdict": kind, "reason": reason[:500], "text": "" if text == own else text, "lost": style.lost(own, text, other) if text else []}


def _key(topic: dict, other: str) -> str:
    return _hash(f"double {topic['id']} {other}")


def hide(c, account: dict, project: str, topic: str, key: str | None) -> None:
    """Einen Hinweis für dieses Konto ausblenden. Ohne key kommen alle dieses Abschnitts zurück."""
    books.require(c, account, project, books.book_of_topic(c, topic), books.EDIT)
    books.project_row(c, project)
    if key:
        c.execute("INSERT OR IGNORE INTO hidden_hints (project, account, topic, key) VALUES (?, ?, ?, ?)", (project, account["id"], topic, key))
    else:
        c.execute("DELETE FROM hidden_hints WHERE project = ? AND account = ? AND topic = ?", (project, account["id"], topic))

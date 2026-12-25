"""Schreibhilfe: findet Absätze, die im selben Buch schon stehen, und Begriffe, die ein anderer Abschnitt erklärt.

Dazu kommen die Hinweise auf unklare Sprache aus style.py. Verglichen wird auf zwei Wegen: Die Wörter immer, die Bedeutung nur,
wenn auf dem KI-Server ein Embedding-Modell liegt (vectors.py).
Alles hier schlägt nur vor. Geändert wird nichts, und verglichen wird nur innerhalb eines Buchs.
"""
import asyncio
import difflib
import json
import math
import re
from functools import lru_cache

import books
import database as db
import links
import llm
import paragraphs
import style
import vectors

MAX_DOUBLE, MAX_LINKS, MAX_STYLE = 4, 3, 3   # wenige gute Hinweise je Abschnitt
# Ab hier gelten zwei Absätze als doppelt. Eingestellt an similar_examples.json, tests/test_similar.py prüft es
SAME_WORDS = .7

_FILLER = set("""der die das den dem des ein eine einen einem einer eines und oder aber auch ist sind war wird werden wurde wurden hat haben
kann können muss müssen soll sollte darf dürfen man sie er es ihr ihre ihnen sich nicht nur noch in im an am auf aus bei beim mit von vom zu
zum zur für über unter nach vor um als wie wenn weil damit dann danach so dort hier diese dieser dieses alle allen jede jeder jedes sowie the
a an and or is are be been was to of on at by for from with if it its this that all can until they""".split())


# ---------- Vergleich der Wörter ----------
@lru_cache(20_000)
def pieces(text: str) -> frozenset[str]:
    """Wortstücke aus je drei Zeichen. So zählen auch verschiedene Beugungen eines Worts als ähnlich."""
    words = (f" {w} " for w in re.findall(r"[\w.-]*\w", text.lower()) if w not in _FILLER)
    return frozenset(w[i:i + 3] for w in words for i in range(len(w) - 2))


def same_words(a: str, b: str) -> float:
    x, y = pieces(a), pieces(b)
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
    for p in paragraphs.prose(text):
        # Links und Code gleich lang überdecken, damit die Stellen stimmen
        clear = re.sub(r"`[^`\n]*`|https?://\S+", lambda m: "\0" * len(m[0]), links.LINK.sub(lambda m: "\0" * len(m[0]), p))
        for term, targets in known.items():
            if len(targets) > 1 or term in own or targets[0]["id"] in done:   # mehrdeutig, hier selbst erklärt oder schon verlinkt
                continue
            found = re.search(style.word_pattern(term), clear)
            if found:
                done.add(targets[0]["id"])
                hints.append({"kind": "link", "own": p, "word": found[0], "before": p[max(0, found.start() - 30):found.start()],
                              "key": paragraphs.key(f"link {targets[0]['id']}"), **_target(targets[0])})
    return hints


def _style_hints(here: dict, text: str, terms: list[dict]) -> list[dict]:
    """Absätze, die sich klarer schreiben lassen. Die auffälligsten zuerst."""
    found = [{"kind": "style", "own": p, "notes": n, "key": paragraphs.key(f"style {p}"), **_target(here)}
             for p in dict.fromkeys(paragraphs.prose(text)) if (n := style.notes(p, here["type"], terms))]
    return sorted(found, key=lambda h: -len(h["notes"]))


def _target(topic: dict) -> dict:
    return {k: topic[k] for k in ("id", "nr", "title")}


# ---------- Hinweise zu einem Abschnitt ----------
async def hints(account: dict, project: str, topic: str, text: str) -> dict:
    """Hinweise zu einem noch nicht gespeicherten Text. Gelesen wird nur das Buch, zu dem der Abschnitt gehört."""
    model = llm.embed_model() if llm.embed_ready() else ""

    def collect():
        with db.read() as c:
            book_id = books.book_of_topic(c, project, topic)
            books.require(c, account, project, book_id, books.EDIT)
            books.project_row(c, project)
            hidden = {r["key"] for r in c.execute("SELECT key FROM hidden_hints WHERE project = ? AND account = ? AND topic = ?",
                                                  (project, account["id"], topic))}
            return links.flat(books.working(c, project, book_id)), hidden, vectors.stored(c, project, model) if model else {}, \
                books.vocabulary(c, project)
    topics, hidden, near, terms = await asyncio.to_thread(collect)
    here = next(t for t in topics if t["id"] == topic)
    own = paragraphs.comparable(text)
    limit = None
    if model and own:
        try:
            limit = await vectors.limit()
            if limit is not None:
                near |= await vectors.of({paragraphs.key(r): r for _, r in own})
        except llm.EmbedError:
            limit = None

    def compare():
        others = [(t, p, r) for t in topics if t["id"] != topic for p, r in paragraphs.comparable(t["text"])]
        if limit is not None and any(paragraphs.key(r) not in near for _, _, r in others):
            missing.append(True)
        found = []
        for n, (p, r) in enumerate(own):
            best = None
            for t, _, other in [*others, *((here, q, s) for q, s in own[:n])]:
                words = same_words(r, other)
                score = words if words >= SAME_WORDS else 0
                a, b = near.get(paragraphs.key(r)), near.get(paragraphs.key(other))
                if limit is not None and a and b and len(a) == len(b) and (meant := math.sumprod(a, b)) >= limit:
                    score = max(score, meant)
                if score and (not best or score > best[0]) and not parallel(r, other):
                    best = score, t, other
            if best:
                score, t, other = best
                found.append((score, {"kind": "double", "own": p, "other": other, "key": _key(t, other), **_target(t)}))
        return found, _link_hints(topics, here, text), _style_hints(here, text, terms)
    missing: list[bool] = []
    double, link, clear = await asyncio.to_thread(compare)
    if missing:
        vectors.index_later(project)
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
            book_id = books.book_of_topic(c, project, topic)
            books.require(c, account, project, book_id, books.EDIT)
            books.project_row(c, project)
            topics = links.flat(books.working(c, project, book_id))
        here = next(t for t in topics if t["id"] == topic)
        for t in topics:
            for p, r in paragraphs.comparable(text if t is here else t["text"]):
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
        found = json.JSONDecoder().raw_decode(answer, answer.index("{"))[0]   # manche Modelle schreiben danach noch etwas
        kind, reason, text = VERDICTS[found["urteil"].strip().lower()], str(found.get("grund") or "").strip(), str(found.get("vorschlag") or "").strip()
    except (ValueError, KeyError, TypeError, AttributeError):
        raise llm.LLMAnswerError("Die Antwort war nicht verständlich. Bitte noch einmal versuchen.") from None
    allowed = {f"#{target['id']}", *(m[2] for m in links.LINK.finditer(own))}
    text = links.LINK.sub(lambda m: m[0] if m[2] in allowed else m[1], text) if kind == "double" else ""
    return {"verdict": kind, "reason": reason[:500], "text": "" if text == own else text, "lost": style.lost(own, text, other) if text else []}


def _key(topic: dict, other: str) -> str:
    return paragraphs.key(f"double {topic['id']} {other}")


def hide(c, account: dict, project: str, topic: str, key: str | None) -> None:
    """Einen Hinweis für dieses Konto ausblenden. Ohne key kommen alle dieses Abschnitts zurück."""
    books.require(c, account, project, books.book_of_topic(c, project, topic), books.EDIT)
    books.project_row(c, project)
    if key:
        c.execute("INSERT OR IGNORE INTO hidden_hints (project, account, topic, key) VALUES (?, ?, ?, ?)", (project, account["id"], topic, key))
    else:
        c.execute("DELETE FROM hidden_hints WHERE project = ? AND account = ? AND topic = ?", (project, account["id"], topic))

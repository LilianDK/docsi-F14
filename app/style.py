"""Klare Sprache: messbare Schreibregeln, Wortliste je Projekt, Umformulieren auf Klick.

Vorbild ist Andrej Karpathys Tipp „80 % des Wegs zu ASD-STE100“ (Simplified Technical English). Die Norm gilt nur für Englisch.
Hier stehen eigene Regeln in ihrem Sinn, die auch für Deutsch passen: eine Richtlinie, keine Prüfung nach der Norm.
Was sich zählen lässt, findet die App ohne KI. Geändert wird nie etwas von selbst.
"""
import asyncio
import re

import books
import database as db
import links
import llm
import marks

WORDS = {"task": 20}      # Wörter je Satz in Anleitungen, sonst WORDS_ELSE
WORDS_ELSE = 25
SLACK = 4                 # erst deutlich darüber gibt es einen Hinweis
MAX_SENTENCES = 6         # je Absatz
MAX_TERMS = 300

_ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s+")
_GAP = re.compile(r"(?<=[.!?])\s+(?=[^a-zäöüß\s])")
_ABBREVIATED = re.compile(r"(?:^|[\s(])(?:[a-zA-Z]|\d+|e\.g|i\.e|usw|bzw|ca|Nr|vgl|ggf|inkl|evtl|max|min|Abs|Kap|Dr|Std|etc)\.$")
_CODE = re.compile(r"`[^`\n]+`")

# „Öffnen Sie …“, aber nicht „Wenn Sie …“
_ORDER = re.compile(r"\b(?!(?:wenn|denn|dann|wann|können|müssen|sollen|dürfen|werden|haben|möchten|wollen|sollten|könnten|den|denen|ihnen)\b)"
                    r"[a-zäöüß]+n\s+Sie\b", re.I)
_CHAIN = re.compile(r"\b(?:und|and),?\s+(?:dann|danach|anschließend|then)\b", re.I)
_TOGETHER = re.compile(r"\b(?:gleichzeitig|während|dabei|gedrückt|while|at the same time)\b", re.I)
# Hauptsatz im Passiv: „wird … gestartet“. In „wenn … gestartet wird“ stört es nicht
_PASSIVE = re.compile(r"\b(?:wird|werden)\b[^,;:]*\b(?!geben\b|gehen\b|gelten\b|gehören\b|gewinnen\b|gestalten\b|gelangen\b)"
                      r"(?:[a-zäöü]*ge[a-zäöüß]{2,}(?:t|en)|[a-zäöüß]+iert|(?:be|ver|er|ent|zer|über|unter)[a-zäöüß]+t)\s*(?:[.!?,;:)]|und\b|oder\b|$)"
                      r"|\b(?:is|are|be|been)\s+(?:not\s+|\w+ly\s+)?(?!need|requir|bas|suppos|call|nam|locat|relat|limit)[a-z]+ed\b")
_ACTOR = re.compile(r"\b(?:automatisch|selbst|von|vom|durch|automatically|by)\b", re.I)
_WARNING = re.compile(r"\b(?:Achtung|Warnung|Vorsicht|Gefahr|Warning|Caution|Danger)\b|\b(?:nicht|nie|niemals|kein\w*|not|never)\b", re.I)


# ---------- Zählen ----------
def limit(kind: str) -> int:
    return WORDS.get(kind, WORDS_ELSE)


def _items(paragraph: str) -> list[str]:
    """Listenpunkte einzeln, sonst der ganze Absatz. Zeilenumbrüche im Absatz zählen nicht."""
    items = []
    for line in paragraph.split("\n"):
        if _ITEM.match(line) or not items:
            items.append(_ITEM.sub("", line, count=1))
        else:
            items[-1] += " " + line
    return [i.strip() for i in items if i.strip()]


def sentences(text: str) -> list[str]:
    found = []
    for part in _GAP.split(text):
        if found and _ABBREVIATED.search(found[-1]):   # „z. B.“, „am 24. Dezember“
            found[-1] += " " + part
        else:
            found.append(part)
    return [s for s in found if re.search(r"\w", s)]


def count(sentence: str) -> int:
    """Wörter eines Satzes. Ein Stück Code und ein Link zählen als ein Wort, wie ein Name."""
    flat = _CODE.sub("X", links.LINK.sub("X", sentence))
    return len([w for w in flat.split() if re.search(r"\w", w)])


def _readable(text: str) -> str:
    return links.LINK.sub(lambda m: m[1], text).replace("`", "").strip()


def _start(sentence: str) -> str:
    words = _readable(sentence).split()
    return " ".join(words[:4]).rstrip(",;:") + (" …" if len(words) > 4 else "")


def word_pattern(term: str) -> str:
    """Muster für ein Wort mit seinen Beugungen: Backup, Backups; Updates, Update."""
    base = re.sub(r"(?:en|es|e|n|s)$", "", term)
    return r"(?<![\w-])" + re.escape(base if len(base) >= 5 else term) + r"(?:en|es|e|n|s)?(?![\w-])"


def _wrong_words(text: str, terms: list[dict]) -> list[tuple[str, str]]:
    """(gefundenes Wort, richtiges Wort). Code zählt nicht, dort steht oft ein fester Name."""
    clear, found = _CODE.sub(" ", links.LINK.sub(lambda m: m[1], text)), []
    for t in terms:
        if t["word"]:
            rest = re.sub(word_pattern(t["word"]), " ", clear, flags=re.I)
            found += [(m[0], t["word"]) for a in t["avoid"] if (m := re.search(word_pattern(a), rest, re.I))]
    return found


def notes(paragraph: str, kind: str, terms: list[dict]) -> list[str]:
    """Was an einem Absatz auffällt, als fertige Sätze. Leer heißt: gut so."""
    if paragraph.lstrip().startswith("|"):
        return []
    paragraph = marks.bare(paragraph, code=True)   # gezählt wird, was man liest
    items, most, found = _items(paragraph), limit(kind), []
    found += [f"Statt „{wrong}“ heißt es hier „{right}“." for wrong, right in _wrong_words(paragraph, terms)[:3]]
    every = [s for i in items for s in sentences(i)]
    long = sorted((s for s in every if count(s) > most + SLACK), key=count, reverse=True)
    if long:
        more = " Als Liste wird es übersichtlicher." if long[0].count(",") >= 3 else ""
        found.append(f"Der Satz „{_start(long[0])}“ hat {count(long[0])} Wörter. Gut sind höchstens {most}.{more}")
    if kind == "task":
        double = next((s for s in every if not _TOGETHER.search(s) and (len(_ORDER.findall(s)) > 1 or _CHAIN.search(s))), None)
        if double:
            found.append(f"„{_start(double)}“ enthält zwei Anweisungen. Besser ist eine je Satz.")
        passive = next((s for s in every if _PASSIVE.search(_readable(s)) and not _ACTOR.search(s)), None)
        if passive:
            found.append(f"„{_start(passive)}“ sagt nicht, wer handelt. Besser ist eine direkte Anweisung.")
    if len(items) == 1 and len(every) > MAX_SENTENCES:
        found.append(f"Der Absatz hat {len(every)} Sätze. Gut sind höchstens {MAX_SENTENCES}.")
    return found


def lost(own: str, new: str, also: str = "") -> list[str]:
    """Zahlen, Code, Links, technische Namen und Warnungen aus own, die in new (oder also) nicht mehr stehen."""
    plain, left = links.LINK.sub(lambda m: m[1], own), new + "\n" + also
    facts = re.findall(r"`[^`\n]+`|\b\d[\d.,:]*\b|\b\w*[a-z0-9_][A-Z]\w*\b|\b[A-ZÄÖÜ][A-ZÄÖÜ0-9]+\b|\b\w+_\w+\b", plain)
    gone = [f.strip("`") for f in dict.fromkeys(facts) if f.strip("`") not in left]
    gone += [m[1] for m in links.LINK.finditer(own) if m[2] not in left and m[1] not in gone]
    if (warned := _WARNING.search(plain)) and not _WARNING.search(left):
        gone.append(warned[0])
    return gone[:5]


# ---------- Wortliste ----------
def save_term(c, account: dict, project: str, term: str, word: str | None, avoid: list[str] = (), short: str = "", note: str = "") -> None:
    """Anlegen oder ändern, word = None löscht. Die Liste gilt für alle Bücher, pflegen darf sie, wer eines davon bearbeitet."""
    books.project_row(c, project)
    if not books.edits(c, account, project):
        raise books.NotFound("Nicht gefunden, oder Sie haben dafür keine Rechte.")
    if word is None:
        c.execute("DELETE FROM terms WHERE project = ? AND id = ?", (project, term))
        return
    if len(books.terms(c, project).keys() - {term}) >= MAX_TERMS:
        raise books.Conflict(f"Die Wortliste ist voll. Mehr als {MAX_TERMS} Einträge gehen nicht.")
    clean = dict.fromkeys(" ".join(a.split()) for a in avoid)
    c.execute("INSERT OR REPLACE INTO terms (project, id, word, avoid, short, note) VALUES (?, ?, ?, ?, ?, ?)",
              (project, term, " ".join(word.split()), "\n".join(a for a in clean if a), " ".join(short.split()), " ".join(note.split())))


# ---------- Umformulieren ----------
async def rephrase(account: dict, project: str, topic: str, own: str) -> dict:
    """Das große Modell schreibt einen Absatz klarer: {text, lost}. Übernommen wird erst auf Klick."""
    def collect():
        with db.read() as c:
            book_id = books.book_of_topic(c, topic)
            books.require(c, account, project, book_id, books.EDIT)
            books.project_row(c, project)
            here = next(t for t in links.flat(books.working(c, project, book_id)) if t["id"] == topic)
            return here["type"], list(books.terms(c, project).values())
    kind, known = await asyncio.to_thread(collect)
    answer = await llm.ask("llm-rephrase", llm.rephrase_messages(own, kind, limit(kind), notes(own, kind, known), known), llm.settings(), topic=topic)
    text = re.sub(r"^\s*<absatz>\s*|\s*</absatz>\s*$", "", answer["text"]).strip()
    if not text:
        raise llm.LLMAnswerError("Die Antwort war leer. Bitte noch einmal versuchen.")
    allowed = {m[2] for m in links.LINK.finditer(own)}
    text = links.LINK.sub(lambda m: m[0] if m[2] in allowed else m[1], text)
    return {"text": "" if text == own.strip() else text, "lost": lost(own, text)}

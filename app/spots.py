"""Stellen der Dokumentation, die eine Aussage betrifft: suchen, zeigen, ändern. Für den Eingang (inbox.py) und den Abgleich mit dem Code (sheets.py).

Eine Stelle ist, was conflicts.passages() liefert, dazu das Urteil aus conflicts.judge(). Sie gilt nur, solange ihr Text genau so dasteht.
"""
import json

import books
import conflicts
import links
import llm
import tables
from api.common import LLM_ERRORS

MAX_TEXT = 200_000        # Zeichen je Abschnitt, wie in api/writing.py
MAX_WITHOUT_AI = 4        # so viele Stellen zeigt die App höchstens, wenn kein Modell sie geprüft hat


def in_books(c, project: str) -> list[dict]:
    """Alle Stellen aller Bücher, jede mit ihrem Buch."""
    return [{**s, "book": b} for b in books.templates(c, project) for s in conflicts.passages(books.working(c, project, b))]


PARTLY = "Einen Teil der Stellen hat die KI nicht geprüft. Mit „Neu suchen“ versucht sie es noch einmal."


async def look(says: dict, spots: list[dict], broken: str) -> tuple[list[dict], str, str, str]:
    """(Stellen, Stand der Suche, Hinweis, warum die KI ausfällt). Ohne KI gibt es nur Stellen mit denselben Worten und kein Urteil."""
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
            return found + conflicts.also(found, spots) + unjudged(missed), "judged", PARTLY if missed else "", broken
    return unjudged(near), "words" if near else "judged", note if near else "", broken


def unjudged(spots: list[dict]) -> list[dict]:
    return [{**s, "verdict": "related", "sure": False, "reason": "", "suggestion": "", "old": "", "new": ""} for s in spots if s["clear"]][:MAX_WITHOUT_AI]


class Texts:
    """Die Stellen der Bücher, die ein Konto lesen darf. Damit zeigen Eingang und Delta-Sheet nur, was noch genau so dasteht."""

    def __init__(self, c, account: dict, project: str):
        self.levels = {b: n for b, n in books.levels(c, account, project).items() if n >= books.COMMENT}
        self.spots, self.topics = {}, {}
        for book_id, template in books.templates(c, project).items():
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


def save(c, account: dict, project: str, topic: str, change) -> None:
    """Einen Abschnitt lesen, ändern und speichern, in einem Schritt. change(text, tables) liefert beides neu."""
    row = c.execute("SELECT title, text, tables, rev FROM topics WHERE project = ? AND id = ?", (project, topic)).fetchone()
    now = dict(row) if row else {"title": "", "text": "", "tables": "[]", "rev": 0}
    text, own = change(now["text"], json.loads(now["tables"]))
    if len(text) > MAX_TEXT:
        raise books.Conflict("Der Abschnitt wäre damit zu lang.")
    books.save_topic(c, account, project, topic, now["title"], text, own, now["rev"])


def replace(c, account: dict, project: str, row: dict, text: str) -> str:
    """Den Änderungsvorschlag einsetzen, liefert den neuen Wortlaut. Nur, wenn die Stelle noch genau einmal so dasteht."""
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
    save(c, account, project, row["topic"], change)
    return text

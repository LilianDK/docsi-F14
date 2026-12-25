"""Eigener Aufbau eines Buchs: Kapitel und Abschnitte hinzufügen, umordnen, herausnehmen. book_template.py ist nur die Startvorlage.

Gespeichert wird je Projekt und Buch ein Baum {id, type, title, sections}. Ohne eigenen Aufbau gilt die Vorlage, auch nach einem Update von docsi.
Nichts geht verloren: Was nicht im Baum steht, behält Text, Tabellen und Kommentare und lässt sich wieder aufnehmen.
"""
import json
import re

import book_template
import books
import database as db
import links

TYPES = ("concept", "task", "reference", "troubleshooting", "glossentry")
OWN = re.compile(r"a[0-9a-f]{16}")   # Kennung eines Abschnitts, den es in der Vorlage nicht gibt. Die Oberfläche wählt sie
HINT = "Eigener Abschnitt. Was hier hineingehört, legen Sie fest."
MOST = 400                           # Kapitel und Abschnitte je Buch


def _row(c, project: str, book: str) -> dict:
    row = c.execute("SELECT tree, own, rev FROM outlines WHERE project = ? AND book = ?", (project, book)).fetchone()
    return {"tree": json.loads(row["tree"]), "own": json.loads(row["own"]), "rev": row["rev"]} if row else {"tree": None, "own": {}, "rev": 0}


def apply(c, project: str, templates: dict[str, dict]) -> dict[str, dict]:
    """Die Bücher mit ihrem eigenen Aufbau statt dem der Vorlage."""
    result = {}
    for book_id, book in templates.items():
        now = _row(c, project, book_id)
        result[book_id] = {**book, "chapters": (now["tree"] and _build(book, now)) or book["chapters"]}   # leer, wenn die Zielgruppe jetzt eine andere Gliederung hat
    return result


def _extras(book: dict) -> list[dict]:
    return links.flat({"chapters": book_template.extras(book)})


def _known(book: dict, own: dict) -> dict[str, dict]:
    """id -> Abschnitt ohne Unterkapitel: aus der Vorlage und selbst angelegt."""
    template = {t["id"]: {k: v for k, v in t.items() if k not in ("sections", "nr", "parent")} for t in [*links.flat(book), *_extras(book)]}
    return template | {i: {"id": i, "type": t["type"], "title": t["title"], "hint": HINT} for i, t in own.items()}


def _build(book: dict, now: dict) -> list[dict]:
    known = _known(book, now["own"])

    def node(n: dict) -> dict:
        sections = [node(s) for s in n.get("sections", []) if s["id"] in known]
        return {**known[n["id"]], "type": n["type"], **({"sections": sections} if sections else {})}
    return [node(n) for n in now["tree"] if n["id"] in known]


def about(c, project: str, book: dict) -> dict:
    """Für die Seite „Aufbau“: {rev, out, extras}. book: die Vorlage.

    out: alles, was es gibt und gerade nicht im Buch steht. extras: Kapitel, die sich zusätzlich hinzufügen lassen.
    """
    now = _row(c, project, book["id"])
    inside = {t["id"] for t in links.flat({"chapters": (now["tree"] and _build(book, now)) or book["chapters"]})}
    parents = {t["id"]: t["parent"] for t in [*links.flat(book), *_extras(book)]}
    more = [{"id": t["id"], "type": t["type"], "title": t["title"], "hint": t["hint"],
             "sections": [{"id": s["id"], "type": s["type"], "title": s["title"]} for s in t.get("sections", []) if s["id"] not in inside]}
            for t in book_template.extras(book) if t["id"] not in inside]
    unused = {i for t in more for i in (t["id"], *(s["id"] for s in t["sections"]))}   # davon steht nur unter „Nicht im Buch“, was jemand benutzt hat
    saved = {r["id"]: r for r in c.execute("SELECT id, title, text, tables FROM topics WHERE project = ?", (project,))}
    notes = {r["topic"]: r["n"] for r in c.execute("SELECT topic, COUNT(*) AS n FROM comments WHERE project = ? GROUP BY topic", (project,))}
    out = []
    for key, t in _known(book, now["own"]).items():
        if key not in inside:
            row = saved.get(key)
            if key in unused and not notes.get(key) and not (row and (row["text"].strip() or row["tables"] != "[]")):
                continue
            out.append({"id": key, "type": t["type"], "title": (row and row["title"]) or t["title"], "parent": parents[key] if key in parents else now["own"][key].get("parent", ""),
                        "own": key not in parents, "written": bool(row and (row["text"].strip() or row["tables"] != "[]")), "comments": notes.get(key, 0)})
    return {"rev": now["rev"], "out": out, "extras": more}


def save(c, account: dict, project: str, book_id: str, tree: list[dict], rev: int) -> dict:
    """tree: [{id, type, title, sections: [{id, type, title}]}]. title zählt nur bei neuen eigenen Abschnitten, sonst gilt die Überschrift aus dem Text."""
    books.require(c, account, project, book_id, books.EDIT)
    books.project_row(c, project)
    templates = books.templates(c)
    book = templates.get(book_id)
    if not book:
        raise books.NotFound("Dieses Buch gibt es nicht.")
    now = _row(c, project, book_id)
    if now["rev"] != rev:
        raise books.Conflict("Jemand anderes hat den Aufbau inzwischen geändert. Bitte noch einmal versuchen.")
    known, own = _known(book, now["own"]), dict(now["own"])
    flat = [(n, "") for n in tree] + [(s, n["id"]) for n in tree for s in n.get("sections", [])]
    ids = [n["id"] for n, _ in flat]
    if not tree or len(ids) != len(set(ids)) or len(ids) > MOST:
        raise books.Conflict(f"Ein Buch braucht mindestens ein Kapitel und höchstens {MOST} Kapitel und Abschnitte, jeden nur einmal.")
    others = {t["id"] for b in books.templates(c, project).values() if b["id"] != book_id for t in links.flat(b)} | {
        i for r in c.execute("SELECT own FROM outlines WHERE project = ? AND book != ?", (project, book_id)) for i in json.loads(r["own"])}
    for n, parent in flat:
        if n["id"] in own:
            own[n["id"]] = {**own[n["id"]], "type": n["type"], "parent": parent}
        elif n["id"] not in known:
            if not OWN.fullmatch(n["id"]) or n["id"] in others:
                raise books.NotFound("Diesen Abschnitt gibt es nicht.")
            own[n["id"]] = {"type": n["type"], "title": n["title"].strip() or "Neuer Abschnitt", "parent": parent}
    # Selbst Angelegtes, das leer geblieben ist, braucht nach dem Herausnehmen niemand mehr
    used = {r["id"] for r in c.execute("SELECT id FROM topics WHERE project = ? AND (TRIM(text) != '' OR tables != '[]')", (project,))} | {
        r["topic"] for r in c.execute("SELECT DISTINCT topic FROM comments WHERE project = ?", (project,))}
    own = {i: t for i, t in own.items() if i in ids or i in used}
    kept = [{"id": n["id"], "type": n["type"], "sections": [{"id": s["id"], "type": s["type"]} for s in n.get("sections", [])]} for n in tree]
    c.execute("INSERT OR REPLACE INTO outlines (project, book, tree, own, who, at, rev) VALUES (?, ?, ?, ?, ?, ?, ?)",
              (project, book_id, db.dumps(kept), db.dumps(own), account["id"], db.now(), rev + 1))
    return about(c, project, book)

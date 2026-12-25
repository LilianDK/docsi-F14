"""Delta-Sheets: je eingelesenem Stand des Codes ein Blatt mit Änderung, Auswirkung auf die Dokumentation und Vorschlag.

Was sich geändert hat, stellt code_facts.py ohne KI fest. Die KI erklärt nur Änderungen, die sich nicht auf eine Einstellung, einen Endpunkt oder
Ähnliches bringen lassen, und formuliert auf Wunsch. Ändern tut die Dokumentation immer eine Person.

Bestehende Dokumentation aus Word oder HTML (documents.py) wird genauso ein Blatt, mit einer Zeile je Abschnitt der Datei (kind "section").
Text, Tabellen und Bilder stehen in data und kommen unverändert in den Abschnitt, den die KI vorschlägt und eine Person bestätigt.

Ob eine Zeile dokumentiert ist, wird bei jedem Öffnen am Text geprüft: Die nötigen Wörter müssen in einer Stelle zusammen dastehen. Offenes bleibt offen,
auch über weitere Abrufe. Ein Blatt lässt sich abschließen, wenn nichts mehr offen ist, danach ist es unveränderlich.
"""
import asyncio
import json
import logging
import re
import zlib

import book_template
import books
import code_facts
import conflicts
import database as db
import documents
import figures
import inventory
import links
import llm
import spots as places
import style
import tables
import xlsx
from api.common import LLM_ERRORS

CORE = book_template.CORE_ID
MAX_ROWS = 3000
STATES = {"done": "Dokumentiert", "open": "Offen", "ignored": "Nicht relevant", "later": "Im neueren Blatt"}
CHANGES = {"new": "Neu", "changed": "Geändert", "gone": "Entfallen", "stale": "Nur in der Dokumentation"}
SOURCES = {"gitlab": "GitLab", "github": "GitHub", "zip": "Hochgeladen", "document": "Dokument"}
_running: dict[str, asyncio.Task] = {}   # Projekt -> laufende Prüfung durch die KI
_log = logging.getLogger("docsi.sheets")


def require(c, account: dict, project: str) -> None:
    """Blätter zeigen Code. Sie sieht nur, wer die vollständige Dokumentation bearbeitet."""
    books.project_row(c, project)
    books.require(c, account, project, CORE, books.EDIT)


# ---------- Steht es schon da? ----------
def _plain(text: str) -> str:
    """Platzhalter in Pfaden vereinheitlichen: {project_id}, <id> und :id heißen in der Dokumentation oft anders."""
    return re.sub(r"\{[^{}\s]*\}|<[a-z_:]+>|(?<=/):\w+", "{}", text)


def _has(text: str, word: str) -> bool:
    return bool(re.search(rf"(?<![\w-]){re.escape(_plain(word))}(?![\w-]|[/.]\w|/?\{{)", text))


class Docs:
    """Alle Stellen aller Bücher, zum Nachsehen, was schon dokumentiert ist."""

    def __init__(self, c, project: str):
        self.spots = places.in_books(c, project)
        self.core = [(s, _plain(s["text"])) for s in self.spots if s["book"] == CORE]
        self.known = {(s["topic"], s["text"]) for s in self.spots}
        self.at = {}   # Wortlaut -> Abschnitt, für schon übernommene Teile einer Datei
        for s in self.spots:
            self.at.setdefault(s["text"], s["topic"])
        self.topics: dict[str, str] = {}
        for spot, text in self.core:
            self.topics[spot["topic"]] = self.topics.get(spot["topic"], "") + "\n" + text

    def where(self, needs: list[str], wide: bool = False) -> dict | None:
        """Erste Stelle, an der alles zusammensteht. wide: Es genügt derselbe Abschnitt."""
        if not needs:
            return None
        hit = next((s for s, text in self.core if all(_has(text, w) for w in needs)), None)
        if not hit and wide:
            topic = next((t for t, text in self.topics.items() if all(_has(text, w) for w in needs)), None)
            hit = topic and next(s for s, _ in self.core if s["topic"] == topic)
        return hit

    def naming(self, needs: list[str]) -> list[dict]:
        return [s for s in self.spots if all(_has(_plain(s["text"]), w) for w in needs)] if needs else []


def _state(row: dict, docs: Docs) -> tuple[str, str]:
    """(Stand, Abschnitt, in dem es steht)."""
    if row["status"] in ("ignored", "later"):
        return row["status"], ""
    if row["status"] == "taken":
        there = [s["text"] for s in docs.spots if s["topic"] == row["topic"]]
        if there if not row["written"] else row["written"] in there:   # ohne written: Eine Person sagt, wo es steht
            return "done", row["topic"]
    if row["kind"] == "section":
        found = [docs.at.get(p) for p in _parts(json.loads(row["data"]))]
        return ("done", found[0]) if found and all(found) else ("open", "")
    if row["kind"] == "code":
        return "open", ""
    if row["change"] == "changed" and any(s["verdict"] == "conflict" and (s["topic"], s["text"]) in docs.known for s in json.loads(row["spots"])):
        return "open", ""   # der alte Wert steht noch irgendwo
    needs = json.loads(row["needs"])
    if row["change"] in ("gone", "stale"):
        return ("open", "") if docs.naming(needs) else ("done", "")
    hit = docs.where(needs, row["kind"] == "table")
    return ("done", hit["topic"]) if hit else ("open", "")


# ---------- Ein neues Blatt ----------
def _spot(spot: dict, verdict: str, reason: str, old: str = "", new: str = "") -> dict:
    return {**{k: spot[k] for k in ("book", "topic", "kind", "text")}, "verdict": verdict, "sure": True, "reason": reason, "old": old, "new": new,
            "suggestion": conflicts.swap(spot["text"], old, new) if old and new else ""}


def _slot(change: dict, topic: dict, siblings: set[str]) -> dict | None:
    """Gibt es im Abschnitt eine Tabelle, die Gleichartiges aufzählt? Dann ist der Vorschlag eine neue Zeile: {caption, head, cells}."""
    for table in topic.get("tables", []):
        rows = table["rows"][table["head"]:]
        if not table["head"] or not rows or any(cell is None for cell in table["rows"][0]):
            continue
        for col in range(len(rows[0])):
            known = [r[col]["t"] for r in rows if r[col] and _plain(r[col]["t"]).strip("`") in siblings]
            if len(known) < 2:
                continue
            head = [cell["t"] for cell in table["rows"][table["head"] - 1]] if all(table["rows"][table["head"] - 1]) else [""] * len(rows[0])
            short = change["kind"] == "module" and not any("/" in k for k in known)
            cells = []
            for i, label in enumerate(head):
                if i == col:
                    cells.append(change["name"].rsplit("/", 1)[-1] if short else change["name"])
                elif re.search(r"standard|vorgabe|default|version", label, re.I):
                    cells.append(change["value"] if change["kind"] != "module" else "")
                elif re.search(r"feld|spalte", label, re.I) and change["kind"] == "table":
                    cells.append(change["value"])
                elif re.search(r"zweck|aufgabe|bedeutung|beschreib|funktion", label, re.I) and change["kind"] == "module":
                    cells.append(change["value"])
                else:
                    cells.append("")
            return {"caption": table["caption"], "head": head, "cells": cells, "code": col}
    return None


def _plan(change: dict, docs: Docs, topics: dict[str, dict], siblings: dict[str, set[str]]) -> dict:
    """Auswirkung und Vorschlag zu einer Änderung: {topic, slot, suggestion, spots, search}."""
    kind, target = change["kind"], change["target"]
    plan = {"topic": "", "slot": None, "suggestion": "", "spots": [], "search": "done"}
    if kind == "code":
        return {**plan, "search": "waiting"}
    names = change["needs"][:2] if kind == "endpoint" else [change["name"]]
    if change["change"] == "gone":
        return {**plan, "spots": [_spot(s, "conflict", "Nennt noch, was es im Code nicht mehr gibt.") for s in docs.naming(change["needs"])[:8]]}
    if change["change"] == "changed" and kind != "table" and change["was"]:
        old = [s for s in docs.naming([change["was"]] if kind == "port" else [*names, change["was"]])]
        if old:
            return {**plan, "spots": [_spot(s, "conflict", f"Nennt noch „{change['was']}“.", change["was"], change["value"]) for s in old[:8]]}
    if kind == "module" and not target:   # ein Modul passt zur Komponentensicht, wenn dort schon Module aus demselben Ordner stehen
        folder = change["name"].rpartition("/")[0]
        near = {n.rsplit("/", 1)[-1] for n in siblings["module"] if n.rpartition("/")[0] == folder}
        target = "kern-komponenten" if sum(_has(docs.topics.get("kern-komponenten", ""), n) for n in near) >= 2 else ""
    if kind == "table" and change["change"] == "changed" and (hit := docs.where([change["name"]])):
        target = hit["topic"]
    if target in topics:
        same = {_plain(n) for n in siblings[kind]} | ({n.rsplit("/", 1)[-1] for n in siblings[kind]} if kind == "module" else set())
        plan |= {"topic": target, "slot": _slot(change, topics[target], same) if change["change"] == "new" else None}
    return {**plan, "suggestion": change["says"]}


def compute(old: dict[str, str] | None, new: dict[str, str]) -> dict:
    """Der Vergleich, ohne Datenbank: {changes, skipped, names}. names: Art -> Namen, die es im Code gibt."""
    changes, skipped = code_facts.compare(old, new)
    names: dict[str, set[str]] = {k: set() for k in code_facts.KINDS}
    for fact in code_facts.facts(new).values():
        names[fact["kind"]].add(fact["name"])
    return {"changes": changes[:MAX_ROWS], "cut": max(0, len(changes) - MAX_ROWS), "skipped": skipped, "names": names}


def snapshot(c, project: str) -> dict[str, str] | None:
    row = c.execute("SELECT files FROM sources WHERE project = ?", (project,)).fetchone()
    return json.loads(zlib.decompress(row["files"])) if row else None


def create(c, account: dict, project: str, new: dict[str, str], found: dict, label: dict) -> dict | None:
    """Blatt anlegen und den Stand merken. label: {source, name, before, after, commits, notes, first}. None ohne jede Änderung."""
    packed = zlib.compress(json.dumps(new, ensure_ascii=False).encode(), 6)
    c.execute("INSERT INTO sources (project, files) VALUES (?, ?) ON CONFLICT (project) DO UPDATE SET files = excluded.files", (project, packed))
    docs = Docs(c, project)
    changes = list(found["changes"])
    if label["first"]:   # Gegenrichtung: steht in der Dokumentation, aber nirgends im Code
        for name, spot in code_facts.stale([s for s in docs.spots if s["book"] == CORE and s["topic"] != "kern-entscheidungen"], new):
            changes.append({"key": f"stale:{name}", "kind": "stale", "change": "stale", "title": f"`{name}` steht nur in der Dokumentation", "says": f"`{name}` kommt im Code nicht vor.", "detail": "",
                            "path": "", "line": 0, "needs": name.split(" ", 1), "target": "", "name": name, "value": "", "was": "", "spot": spot})
    if not changes:
        return None
    topics = {t["id"]: t for t in links.flat(books.working(c, project, CORE))}
    n = c.execute("SELECT COALESCE(MAX(n), 0) + 1 FROM sheets WHERE project = ?", (project,)).fetchone()[0]
    sheet = db.new_id()
    notes = label["notes"] + ([f"{found['cut']} weitere Änderungen passen nicht mehr auf das Blatt."] if found["cut"] else [])
    c.execute("INSERT INTO sheets (id, project, n, source, name, before, after, commits, notes, first, skipped, who, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
              (sheet, project, n, label["source"], label["name"], label["before"], label["after"], db.dumps(label["commits"]), db.dumps(notes[:50]), label["first"], found["skipped"], account["id"], db.now()))
    # Was ein neueres Blatt zum selben Thema sagt, löst die offene Zeile im älteren ab
    keys = [ch["key"] for ch in changes]
    for start in range(0, len(keys), 500):
        part = keys[start:start + 500]
        c.execute(f"UPDATE sheet_rows SET status = 'later', reason = ? WHERE status = 'open' AND key IN ({','.join('?' * len(part))}) "
                  "AND kind != 'code' AND sheet IN (SELECT id FROM sheets WHERE project = ? AND closed IS NULL AND id != ?)", (f"Blatt {n}", *part, project, sheet))
    for i, ch in enumerate(changes, 1):
        plan = {"topic": "", "slot": None, "suggestion": "", "search": "done", "spots": [_spot(s, "related", "Steht nur hier, nicht im Code.") for s in docs.naming(ch["needs"])[:8]]} if ch["change"] == "stale" \
            else _plan(ch, docs, topics, found["names"])
        c.execute("INSERT INTO sheet_rows (id, sheet, n, key, kind, change, title, says, detail, path, line, needs, topic, slot, suggestion, spots, search) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  (db.new_id(), sheet, i, ch["key"], ch["kind"], ch["change"], ch["title"], ch["says"], ch["detail"], ch["path"], ch["line"], db.dumps(ch["needs"]), plan["topic"],
                   plan["slot"] and db.dumps(plan["slot"]), plan["suggestion"], db.dumps(plan["spots"]), plan["search"]))
    return {"id": sheet, "n": n}


def take_in(account: dict, project: str, files: dict[str, bytes], label: dict, repo: dict | None = None) -> dict:
    """Neuen Stand übernehmen: Code-Übersicht, gemerkter Stand und Blatt. Läuft in einem eigenen Thread."""
    new, notes = code_facts.texts(files)
    if not new:
        raise inventory.InventoryError("Darin ist keine lesbare Quelltext-Datei.")
    with db.read() as c:
        require(c, account, project)
        old = snapshot(c, project)
    found = compute(old, new)
    try:
        listing = inventory.build(files)
    except inventory.InventoryError:   # Projekte ohne Python haben keine Übersicht der Klassen und Funktionen
        listing = {**inventory.EMPTY, "notes": ["Kein Python-Code gefunden. Die Referenz aus dem Code gibt es nur für Python."]}
    with db.write() as c:
        require(c, account, project)
        if snapshot(c, project) != old:
            raise books.Conflict("Gerade hat jemand anderes einen neuen Stand eingelesen. Bitte neu laden.")
        c.execute("UPDATE projects SET inventory = ? WHERE id = ?", (db.dumps(listing), project))
        if repo:
            c.execute("UPDATE repos SET sha = ?, at = ? WHERE project = ? AND url = ?", (repo["sha"], db.now(), project, repo["url"]))
        return {"sheet": create(c, account, project, new, found, {**label, "notes": notes, "first": old is None}), "files": len(new)}


# ---------- Bestehende Dokumentation ----------
def _parts(data: dict) -> list[str]:
    """Was von einem Abschnitt der Datei in der Dokumentation stehen muss, so geschrieben wie bei conflicts.passages()."""
    return [s["text"] for s in conflicts.passages({"chapters": [{"id": "x", "title": "", "text": data["text"], "tables": data["tables"]}]})]


def take_document(account: dict, project: str, name: str, found: list[dict], notes: list[str]) -> dict:
    """Blatt zu einer Datei anlegen: eine Zeile je Abschnitt. Die Bilder liegen danach beim Projekt."""
    with db.write() as c:
        require(c, account, project)
        n = c.execute("SELECT COALESCE(MAX(n), 0) + 1 FROM sheets WHERE project = ?", (project,)).fetchone()[0]
        sheet, seen = db.new_id(), {}
        c.execute("INSERT INTO sheets (id, project, n, source, name, before, after, commits, notes, first, skipped, who, at) VALUES (?, ?, ?, 'document', ?, '', '', '[]', ?, 0, 0, ?, ?)",
                  (sheet, project, n, name[:200], db.dumps(notes[:50]), account["id"], db.now()))
        for i, part in enumerate(found, 1):
            text = part["text"]
            for key, data in part["images"].items():
                text = text.replace(f"datei: {key}\n", f"datei: {books.add_image(c, project, CORE, data)}\n")
            title = " › ".join([*part["path"], part["title"]])
            seen[title] = seen.get(title, 0) + 1
            key = f"section:{title}" + (f" ({seen[title]})" if seen[title] > 1 else "")
            c.execute("UPDATE sheet_rows SET status = 'later', reason = ? WHERE status = 'open' AND key = ? AND sheet IN (SELECT id FROM sheets WHERE project = ? AND closed IS NULL AND id != ?)", (f"Blatt {n}", key, project, sheet))
            c.execute("INSERT INTO sheet_rows (id, sheet, n, key, kind, change, title, says, detail, path, line, needs, topic, suggestion, spots, search, data) VALUES (?, ?, ?, ?, 'section', 'new', ?, '', '', '', 0, '[]', '', '', '[]', 'waiting', ?)",
                      (db.new_id(), sheet, i, key, title[:500], db.dumps({"title": "" if part["title"] == documents.BEFORE else part["title"], "text": text, "tables": part["tables"]})))
    return {"id": sheet, "n": n}


async def _find_topic(row: dict, topics: list[dict], broken: str) -> tuple[str, str, str]:
    """(Abschnitt, Begründung, warum die KI ausfällt). Ohne KI zählen gleiche Wörter in Titel und Beschreibung."""
    data = json.loads(row["data"])
    same = next((t["id"] for t in topics if t["title"].casefold() == data["title"].casefold()), "")
    if same:
        return same, "", broken
    if not broken:
        try:
            answer = await llm.ask("llm-place-section", llm.place_messages(row["title"], data["text"], topics), llm.settings())
            found = read_place(answer["text"], {t["id"] for t in topics})
            return found["topic"], found["reason"], broken
        except LLM_ERRORS as exc:
            broken = llm.error_text(exc, llm.settings()) if not isinstance(exc, llm.LLMAnswerError) else broken
    near = await conflicts.candidates({"text": f"{row['title']}. {data['text'][:600]}", "quote": data["title"]}, [{"topic": t["id"], "title": t["title"], "text": t["hint"], "about": t["over"], "kind": "text"} for t in topics], 1)
    return (near[0]["topic"], "Nur nach gleichen Wörtern zugeordnet, bitte prüfen.", broken) if near and near[0]["clear"] else ("", broken, broken)


def read_place(text: str, known: set[str]) -> dict:
    """Antwort der KI: {topic, reason}. topic ist leer, wenn nichts passt."""
    found = _json(text)
    topic = found.get("abschnitt")
    if topic and topic not in known:
        raise llm.LLMAnswerError("Die KI nennt einen Abschnitt, den es nicht gibt.")
    return {"topic": topic or "", "reason": " ".join(str(found.get("grund") or "").split())[:300]}


def section_text(data: dict, topic: dict) -> str:
    """Text aus der Datei für diesen Abschnitt. Heißt er dort anders oder steht hier schon etwas, kommt der alte Titel als Zwischenüberschrift davor."""
    return data["text"] if not data["title"] or data["title"].casefold() == topic["title"].casefold() and not topic["text"].strip() else f"## {data['title']}\n\n{data['text']}"


def take(c, account: dict, project: str, sheet: str, rows: list[str], topic: str, text: str | None) -> int:
    """Abschnitte einer Datei in die Dokumentation übernehmen, in der Reihenfolge der Datei. topic leer: der vorgeschlagene. Liefert, wie viele."""
    _open(c, account, project, sheet)
    count = 0
    chosen = set(rows)
    for row in c.execute("SELECT * FROM sheet_rows WHERE sheet = ? AND kind = 'section' AND status = 'open' ORDER BY n", (sheet,)).fetchall():
        goal = topic or row["topic"]
        if row["id"] not in chosen or not goal:
            continue
        book, data = books.book_of_topic(c, project, goal), json.loads(row["data"])
        books.require(c, account, project, book, books.EDIT)
        here = next(t for t in links.flat(books.working(c, project, book)) if t["id"] == goal)
        mine = text if text is not None else section_text(data, here)
        if not mine.strip():
            raise books.Conflict("Es gibt keinen Text zum Übernehmen.")
        if book != CORE:
            for image in figures.files({"chapters": [{"id": "x", "title": "", "text": mine}]}):
                books.add_image(c, project, book, books.image(c, account, project, CORE, image)[0])

        def change(now: str, own: list[dict]) -> tuple[str, list[dict]]:
            moved = re.sub(r"^\[Tabelle (\d+)\]$", lambda m: f"[Tabelle {int(m[1]) + len(own)}]", mine, flags=re.M)
            return "\n\n".join(p for p in (now.rstrip(), moved.strip()) if p), [*own, *data["tables"]]
        places.save(c, account, project, goal, change)
        _done(c, account, row["id"], goal, next(iter(_parts({"text": mine, "tables": data["tables"]})), ""))
        count += 1
    return count


# ---------- Prüfung durch die KI, im Hintergrund ----------
def explain_later(project: str) -> None:
    if project not in _running:
        _running[project] = task = asyncio.create_task(_explain(project))
        task.add_done_callback(lambda _: _running.pop(project, None))


def _next(project: str) -> tuple | None:
    with db.read() as c:
        row = c.execute("SELECT r.*, s.commits FROM sheet_rows r JOIN sheets s ON s.id = r.sheet WHERE s.project = ? AND s.closed IS NULL AND r.search = 'waiting' AND r.status = 'open' ORDER BY s.n DESC, r.n LIMIT 1",
                        (project,)).fetchone()
        if not row:
            return None
        core = books.working(c, project, CORE)
        hints = {t["id"]: t["hint"] for t in links.flat(books.templates(c, project)[CORE])}
        topics = [{"id": t["id"], "nr": f"{i}{f'.{j}' if j else ''}", "title": t["title"], "hint": hints[t["id"]], "over": ch["title"] if j else ""} for i, ch in enumerate(core["chapters"], 1) for j, t in enumerate([ch, *ch.get("sections", [])])]
        return dict(row), [] if row["kind"] == "section" else places.in_books(c, project), topics


async def _explain(project: str) -> None:
    broken = ""
    while todo := await asyncio.to_thread(_next, project):
        row, everything, topics = todo
        says, spots, note, state, topic = row["says"], [], "", "done", ""
        try:
            if row["kind"] == "section":
                topic, note, broken = await _find_topic(row, topics, broken)
                await asyncio.to_thread(_store, row, says, spots, note, state, topic)
                continue
            if broken:
                raise llm.LLMAnswerError(broken)
            answer = await llm.ask("llm-code-change", llm.code_change_messages(row["path"], row["detail"], [c["title"] for c in json.loads(row["commits"])]), llm.settings())
            told = read_change(answer["text"])
            says = told["says"] or says
            if told["matters"]:
                spots, _, note, _ = await places.look({"kind": "Änderung im Code", "text": says, "quote": ""}, everything, "")
                topic = next((s["topic"] for s in spots if s["book"] == CORE), "")
            else:
                note = "Die KI vermutet keine Auswirkung auf die Dokumentation."
        except LLM_ERRORS as exc:
            state, note = "failed", str(exc) if broken else llm.error_text(exc, llm.settings())
            if not isinstance(exc, llm.LLMAnswerError):
                broken = note
        except Exception:   # eine Zeile darf die übrigen nicht aufhalten
            _log.exception("Prüfung einer Änderung fehlgeschlagen")
            state, note = "failed", "Die Prüfung ist fehlgeschlagen."
        await asyncio.to_thread(_store, row, says, spots, note, state, topic)


def _store(row: dict, says: str, spots: list[dict], note: str, state: str, topic: str) -> None:
    keep = [{k: s[k] for k in ("book", "topic", "kind", "text", "verdict", "sure", "reason", "old", "new", "suggestion")} for s in spots]
    with db.write() as c:
        c.execute("UPDATE sheet_rows SET says = ?, spots = ?, note = ?, search = ?, topic = ?, suggestion = ? WHERE id = ? AND search = 'waiting' AND sheet IN (SELECT id FROM sheets WHERE closed IS NULL)",
                  (says, db.dumps(keep), note, state, topic, says if says != row["says"] and "keine Auswirkung" not in note else "", row["id"]))


def _json(text: str) -> dict:
    try:
        found = json.JSONDecoder().raw_decode(text[text.index("{"):])[0]
    except ValueError:
        found = None
    if not isinstance(found, dict):
        raise llm.LLMAnswerError("Die KI hat nicht im erwarteten Format geantwortet.")
    return found


def read_change(text: str) -> dict:
    """Antwort der KI: {says, matters}."""
    found = _json(text)
    if not isinstance(found.get("aussage"), str):
        raise llm.LLMAnswerError("Die KI hat nicht im erwarteten Format geantwortet.")
    return {"says": " ".join(found["aussage"].split())[:600], "matters": found.get("dokumentation") is not False}


def again(c, account: dict, project: str, sheet: str) -> None:
    """Zeilen, bei denen die KI ausfiel, noch einmal prüfen."""
    _open(c, account, project, sheet)
    c.execute("UPDATE sheet_rows SET search = 'waiting', note = '' WHERE sheet = ? AND search = 'failed'", (sheet,))


# ---------- Lesen ----------
def _sheet(c, account: dict, project: str, sheet: str) -> dict:
    require(c, account, project)
    row = c.execute("SELECT * FROM sheets WHERE project = ? AND id = ?", (project, sheet)).fetchone()
    if not row:
        raise books.NotFound("Dieses Blatt gibt es nicht.")
    return dict(row)


def _open(c, account: dict, project: str, sheet: str) -> dict:
    row = _sheet(c, account, project, sheet)
    if row["closed"]:
        raise books.Conflict("Dieses Blatt ist abgeschlossen und lässt sich nicht mehr ändern.")
    return row


def _people(c) -> dict[str, str]:
    return {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM accounts")}


def _rows(c, sheet: dict, docs: Docs, people: dict[str, str], levels: dict[str, int]) -> list[dict]:
    nr = {s["topic"]: {"nr": s["nr"], "title": s["title"], "book": s["book"]} for s in docs.spots}
    nr |= {t["id"]: {"nr": t["nr"], "title": t["title"], "book": CORE} for t in links.flat(books.working(c, sheet["project"], CORE))}
    rows = []
    for r in c.execute("SELECT * FROM sheet_rows WHERE sheet = ? ORDER BY n", (sheet["id"],)):
        state, topic = _state(dict(r), docs)
        spots = [{**s, "index": i, "gone": (s["topic"], s["text"]) not in docs.known, "can": levels.get(s["book"], 0) >= books.EDIT, "where": nr.get(s["topic"], {"nr": "", "title": s["topic"], "book": s["book"]})}
                 for i, s in enumerate(json.loads(r["spots"])) if levels.get(s["book"], 0) >= books.COMMENT]
        rows.append({**{k: r[k] for k in ("id", "n", "kind", "change", "title", "says", "detail", "path", "line", "suggestion", "search", "note", "reason", "at")}, "state": state, "spots": spots,
                     "slot": json.loads(r["slot"]) if r["slot"] else None, "data": json.loads(r["data"]) if r["data"] else None, "filled": r["kind"] == "section" and bool(docs.topics.get(r["topic"], "").strip()), "who": people.get(r["who"], ""), "topic": r["topic"], "where": nr.get(r["topic"]), "found": {"id": topic, **nr[topic]} if topic in nr else None})
    return rows


def counts(rows: list[dict]) -> dict:
    return {"total": len(rows), **{s: sum(r["state"] == s for r in rows) for s in STATES}}


def _about(row: dict, people: dict[str, str]) -> dict:
    return {**{k: row[k] for k in ("id", "n", "source", "name", "before", "after", "at", "closed", "skipped")}, "first": bool(row["first"]),
            "who": people.get(row["who"], ""), "closer": people.get(row["closer"], "") if row["closer"] else ""}


def _release(c, sheet: dict) -> int | None:
    """Das erste Release der vollständigen Dokumentation nach dem Abschließen: Darin stehen die Entscheidungen dieses Blatts."""
    return sheet["closed"] and c.execute("SELECT MIN(n) FROM releases WHERE project = ? AND book = ? AND at >= ?", (sheet["project"], CORE, sheet["closed"])).fetchone()[0]


def overview(c, account: dict, project: str) -> dict:
    require(c, account, project)
    docs, people, levels = Docs(c, project), _people(c), books.levels(c, account, project)
    repo = c.execute("SELECT kind, url, branch, sha, at, token != '' AS token FROM repos WHERE project = ?", (project,)).fetchone()
    listed = []
    for row in map(dict, c.execute("SELECT * FROM sheets WHERE project = ? ORDER BY n DESC", (project,))):
        count = json.loads(row["final"])["counts"] if row["closed"] else counts(_rows(c, row, docs, people, levels))
        listed.append({**_about(row, people), "counts": count, "release": _release(c, row)})
    return {"repo": repo and {**dict(repo), "token": bool(repo["token"])}, "sheets": listed, "can": {"connect": bool(account["admin"])}}


def read(c, account: dict, project: str, sheet: str) -> dict:
    row, people, levels = _sheet(c, account, project, sheet), _people(c), books.levels(c, account, project)
    if row["closed"]:
        rows = [{**r, "spots": [s for s in r["spots"] if levels.get(s["book"], 0) >= books.COMMENT]} for r in json.loads(row["final"])["rows"]]
    else:
        rows = _rows(c, row, Docs(c, project), people, levels)
    return {**_about(row, people), "commits": json.loads(row["commits"]), "notes": json.loads(row["notes"]), "rows": rows, "counts": counts(rows), "release": _release(c, row),
            "waiting": sum(r["search"] == "waiting" and r["state"] == "open" for r in rows)}


# ---------- Entscheiden ----------
def _row(c, account: dict, project: str, sheet: str, row: str) -> dict:
    _open(c, account, project, sheet)
    found = c.execute("SELECT * FROM sheet_rows WHERE sheet = ? AND id = ?", (sheet, row)).fetchone()
    if not found:
        raise books.NotFound("Diese Zeile gibt es nicht.")
    return dict(found)


def _done(c, account: dict, row: str, topic: str, written: str) -> None:
    c.execute("UPDATE sheet_rows SET status = 'taken', topic = ?, written = ?, reason = '', who = ?, at = ? WHERE id = ?", (topic, written, account["id"], db.now(), row))


def write(c, account: dict, project: str, sheet: str, row: str, topic: str, text: str, cells: list[str]) -> None:
    """Vorschlag in die Dokumentation schreiben: als neue Tabellenzeile (cells) oder als Absatz ans Ende des Abschnitts."""
    found = _row(c, account, project, sheet, row)
    book = books.book_of_topic(c, project, topic)
    books.require(c, account, project, book, books.EDIT)
    if cells:
        slot = json.loads(found["slot"] or "null")
        if not slot or topic != found["topic"] or len(cells) != len(slot["cells"]):
            raise books.Conflict("Zu dieser Tabelle passt die Zeile nicht mehr. Bitte dort von Hand ergänzen.")
        line = [{"t": t.strip(), **({"m": 1} if i == slot["code"] else {})} for i, t in enumerate(cells)]

        def change(now: str, own: list[dict]) -> tuple[str, list[dict]]:
            table = next((t for t in own if t["caption"] == slot["caption"] and len(t["rows"][0]) == len(line)), None)
            if not table:
                raise books.Conflict("Die Tabelle gibt es so nicht mehr. Bitte dort von Hand ergänzen.")
            table["rows"].append(line)
            return now, own
        places.save(c, account, project, topic, change)
        return _done(c, account, row, topic, conflicts.line(line))
    parts = tables.paragraphs(text)
    if not parts:
        raise books.Conflict("Es gibt keinen Text zum Übernehmen.")
    places.save(c, account, project, topic, lambda now, own: ("\n\n".join([now.rstrip(), *parts]).strip(), own))
    return _done(c, account, row, topic, parts[0])


def replace(c, account: dict, project: str, sheet: str, row: str, index: int, text: str) -> None:
    """Eine betroffene Stelle ändern. Nur, wenn sie noch genau so dasteht."""
    found = _row(c, account, project, sheet, row)
    spots = json.loads(found["spots"])
    if index >= len(spots):
        raise books.NotFound("Diese Stelle gibt es nicht.")
    spot = spots[index]
    books.require(c, account, project, spot["book"], books.EDIT)
    spot |= {"text": places.replace(c, account, project, spot, text), "verdict": "changed", "suggestion": "", "old": "", "new": "", "reason": ""}
    c.execute("UPDATE sheet_rows SET spots = ? WHERE id = ?", (db.dumps(spots), row))
    if found["kind"] == "code" and not any(s["verdict"] == "conflict" for s in spots):
        _done(c, account, row, spot["topic"], spot["text"])


def decide(c, account: dict, project: str, sheet: str, rows: list[str], status: str, reason: str, topic: str) -> None:
    """„Nicht relevant“ mit Begründung, „steht schon in …“ oder wieder offen."""
    _open(c, account, project, sheet)
    if status == "ignored" and not reason:
        raise books.Conflict("Bitte kurz begründen, warum das nicht in die Dokumentation gehört.")
    if status == "taken":
        books.require(c, account, project, books.book_of_topic(c, project, topic), books.COMMENT)
    for row in rows:
        c.execute("UPDATE sheet_rows SET status = ?, reason = ?, written = '', topic = CASE WHEN ? = 'taken' THEN ? ELSE topic END, who = ?, at = ? WHERE id = ? AND sheet = ? AND status != 'later'",
                  (status, reason if status == "ignored" else "", status, topic, None if status == "open" else account["id"], None if status == "open" else db.now(), row, sheet))


def close(c, account: dict, project: str, sheet: str) -> None:
    """Festhalten, wie das Blatt jetzt dasteht. Alle Zeilen müssen entschieden sein."""
    row = _open(c, account, project, sheet)
    everything = dict.fromkeys(books.templates(c, project), books.EDIT)   # das Archiv hält alles fest, beim Lesen gelten wieder die Rechte
    rows = _rows(c, row, Docs(c, project), _people(c), everything)
    count = counts(rows)
    if count["open"]:
        raise books.Conflict(f"Es sind noch {count['open']} Zeilen offen.")
    c.execute("UPDATE sheets SET final = ?, closer = ?, closed = ? WHERE id = ?", (db.dumps({"rows": rows, "counts": count}), account["id"], db.now(), sheet))


# ---------- Formulieren und Export ----------
async def wording(account: dict, project: str, sheet: str, row: str, topic: str) -> dict:
    """Die KI schreibt die Änderung als Absatz für den Abschnitt: {text, lost}. Gespeichert wird nichts."""
    def collect():
        with db.read() as c:
            found, book = _row(c, account, project, sheet, row), books.book_of_topic(c, project, topic)
            books.require(c, account, project, book, books.EDIT)
            return found, next(t for t in links.flat(books.working(c, project, book)) if t["id"] == topic), books.vocabulary(c, project)
    found, here, terms = await asyncio.to_thread(collect)
    answer = await llm.ask("llm-word-change", llm.code_text_messages(found["says"], found["detail"], here, style.limit(here["type"]), terms), llm.settings(), topic=topic)
    text = links.LINK.sub(lambda m: m[1], answer["text"]).strip()[:5000]
    return {"text": text, "lost": style.lost(found["says"], text)}


def place(row: dict) -> str:
    """Spalte „Auswirkung“ als Text, für den Export."""
    name = lambda w: f"{w['nr']} {w['title']}".strip()   # noqa: E731
    if row["found"]:
        return f"Steht in {name(row['found'])}"
    if row["spots"]:
        return "\n".join(dict.fromkeys(name(s["where"]) + (f": {s['reason']}" if s["reason"] else "") for s in row["spots"]))
    if row["data"] and row["where"]:
        return f"Passt in {name(row['where'])}" + (f"\n{row['note']}" if row["note"] else "")
    return f"Fehlt in {name(row['where'])}" if row["where"] else row["note"] if row["note"] or row["state"] != "open" else "Passt zu keinem Kapitel"


def _proposal(row: dict) -> str:
    if row["data"]:
        return "\n\n".join(tables.words(row["data"]))
    if row["slot"]:
        return "Neue Zeile: " + " | ".join(row["slot"]["cells"])
    return "\n".join(s["suggestion"] for s in row["spots"] if s["suggestion"]) or row["suggestion"]


def excel(sheet: dict, project: str) -> bytes:
    n = sheet["counts"]
    about = [f"Delta-Sheet {sheet['n']}, {project}", f"{SOURCES[sheet['source']]}: {sheet['name']}", (f"Stand {sheet['before'] or 'leer'} → {sheet['after']}, " if sheet["after"] else "") + f"eingelesen {sheet['at'][:16].replace('T', ' ')} UTC von {sheet['who']}",
             f"{n['total']} Zeilen: {n['done']} dokumentiert, {n['open']} offen, {n['ignored']} nicht relevant" + (f", {n['later']} im neueren Blatt" if n["later"] else ""),
             f"Abgeschlossen {sheet['closed'][:16].replace('T', ' ')} UTC von {sheet['closer']}" + (f", Release {sheet['release']}" if sheet["release"] else "") if sheet["closed"] else "Noch nicht abgeschlossen"]
    rows = [[str(r["n"]), CHANGES[r["change"]], r["title"], f"{r['path']}:{r['line']}" if r["path"] else "", r["says"], place(r), _proposal(r), STATES[r["state"]], r["who"], (r["at"] or "")[:16].replace("T", " "), r["reason"]]
            for r in sheet["rows"]]
    rows = [[cell.replace("`", "") for cell in row] for row in rows]
    return xlsx.build(f"Delta-Sheet {sheet['n']}", about, ["Nr.", "Art", "Änderung", "Fundstelle", "Was gilt jetzt", "Auswirkung auf die Dokumentation", "Vorschlag", "Stand", "Entschieden von", "Am (UTC)", "Begründung"],
                      rows, [6, 12, 40, 32, 46, 40, 46, 16, 18, 17, 34])

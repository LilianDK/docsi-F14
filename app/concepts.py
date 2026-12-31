"""Begriffsmodell: Begriffe eines Projekts, ihre Arten und Beziehungen, in jeder Sprache aus languages.py.

Begriffe gelten im ganzen Projekt. Jedes Buch zeigt davon nur, was darin vorkommt, und kann Begriffe ausblenden, dazunehmen oder anders erklären.
Eingelesenes ist ein Vorschlag. In die anderen Bücher, zur Schreibhilfe und zur KI kommt nur, was eine Person bestätigt hat.
In ein Release kommt mit, was of_book() aufzählt: nur Bestätigtes, ohne Geplantes und ohne Fundstellen.
"""
import json
import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, ValidationError, field_validator

import abbreviations
import book_template
import books
import database as db
import links
from languages import LANGUAGES, MAIN

MAX_FILE = 10 * 1024 * 1024
MOST = {"kind": 60, "verb": 60, "concept": 2000, "link": 5000}
CORE = book_template.CORE_ID

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,60}$")]


def _text(most: int, least: int = 0):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=least, max_length=most)]


class KindText(BaseModel):
    name: _text(60, 1)  # Name in dieser Sprache
    note: _text(600) = ""  # Erklärung in dieser Sprache


class VerbText(KindText):
    inverse: _text(60) = ""   # „nutzt“ in der anderen Richtung: „wird genutzt von“


class ConceptText(BaseModel):
    name: _text(80, 1)  # Name des Begriffs in dieser Sprache
    short: _text(20) = ""  # Kurzform
    also: list[_text(80, 1)] = Field([], max_length=20)  # andere Wörter für denselben Begriff
    avoid: list[_text(80, 1)] = Field([], max_length=20)  # Wörter, die man dafür nicht schreiben soll
    note: _text(600) = ""  # Erklärung in dieser Sprache


class FileConceptText(ConceptText):
    books: dict[Slug, _text(600)] = {}  # eigene Erklärung je Buch


class Place(BaseModel):
    source: Literal["doku", "code", "anforderung"]  # wo die Stelle steht: Dokumentation, Code oder Anforderung
    topic: _text(80) = ""  # Abschnitt der Dokumentation
    file: _text(300) = ""  # Datei im Code
    line: int = Field(0, ge=0)  # Zeile in der Datei, 0 = unbekannt
    quote: _text(400) = ""  # Wortlaut der Stelle


class Entry(BaseModel):
    @field_validator("texts", check_fields=False)
    @classmethod
    def _languages(cls, texts):
        if MAIN not in texts:
            raise ValueError(f"Der Text auf {LANGUAGES[MAIN]} fehlt")
        return {k: v for k, v in texts.items() if k in LANGUAGES}


class Kind(Entry):
    texts: dict[str, KindText]  # Name und Erklärung der Art, je Sprache


class Verb(Entry):
    texts: dict[str, VerbText]  # Name der Beziehungsart in beide Richtungen, je Sprache


class Concept(Entry):
    kind: Slug  # Art des Begriffs
    texts: dict[str, ConceptText]  # Name, Kurzform und Erklärung, je Sprache
    planned: bool = False  # nur geplant, gibt es noch nicht
    places: list[Place] = Field([], max_length=50)  # Stellen, die den Begriff belegen


class Link(BaseModel):
    source: Slug  # Begriff, von dem die Beziehung ausgeht
    verb: Slug  # Art der Beziehung
    target: Slug  # Begriff, auf den sie zeigt
    note: _text(600) = ""  # Erklärung der Beziehung
    planned: bool = False  # nur geplant, gibt es noch nicht
    shared: bool = False   # auch in Büchern zeigen, in denen die Beziehung selbst nicht belegt ist
    places: list[Place] = Field([], max_length=50)  # Stellen, die die Beziehung belegen


MODELS = {"kind": Kind, "verb": Verb, "concept": Concept, "link": Link}


class _InFile(BaseModel):
    id: Slug  # Kennung des Eintrags
    status: Literal["vorhanden", "geplant"] = "vorhanden"  # gibt es schon oder ist geplant


class FileKind(_InFile, Kind):
    pass


class FileVerb(_InFile, Verb):
    pass


class FileConcept(_InFile, Concept):
    texts: dict[str, FileConceptText]  # Name, Kurzform und Erklärung, je Sprache


class FileLink(_InFile, Link):
    pass


class File(BaseModel):
    format: Literal["docsi-begriffsmodell"]  # Name des Dateiformats
    version: Literal[1]  # Version des Dateiformats
    kind: list[FileKind] = Field([], max_length=MOST["kind"])  # Arten von Begriffen
    verb: list[FileVerb] = Field([], max_length=MOST["verb"])  # Arten von Beziehungen
    concept: list[FileConcept] = Field([], max_length=MOST["concept"])  # Begriffe
    link: list[FileLink] = Field([], max_length=MOST["link"])  # Beziehungen


class FileError(ValueError):
    """Die Datei ist kein lesbares Begriffsmodell."""


def _pair(german: str, english: str, back: tuple[str, str] | None = None) -> dict:
    return {"texts": {code: {"name": name, "note": "", **({"inverse": back[i]} if back else {})} for i, (code, name) in enumerate((("de", german), ("en", english)))}}


# Womit ein Projekt ohne eigenes Modell anfängt
FIRST = {
    "kind": {"komponente": _pair("Komponente", "Component"), "schnittstelle": _pair("Schnittstelle", "Interface"), "daten": _pair("Daten", "Data"),
             "rolle": _pair("Rolle", "Role"), "anforderung": _pair("Anforderung", "Requirement"), "begriff": _pair("Begriff", "Term")},
    "verb": {"nutzt": _pair("nutzt", "uses", ("wird genutzt von", "is used by")), "teil-von": _pair("ist Teil von", "is part of", ("besteht aus", "consists of")),
             "ersetzt": _pair("ersetzt", "replaces", ("wird ersetzt durch", "is replaced by")), "erfuellt": _pair("erfüllt", "fulfils", ("wird erfüllt von", "is fulfilled by"))},
}


# ---------- Lesen ----------
def entries(c, project: str) -> dict[str, dict[str, dict]]:
    """sort -> id -> Eintrag."""
    found = {sort: {} for sort in MODELS}
    for r in c.execute("SELECT * FROM concepts WHERE project = ? ORDER BY sort, id", (project,)):
        found[r["sort"]][r["id"]] = {**json.loads(r["data"]), "confirmed": bool(r["confirmed"]), "rev": r["rev"]}
    for sort, first in FIRST.items():
        found[sort] = found[sort] or {i: {**v, "confirmed": True, "rev": 0} for i, v in first.items()}
    return found


def words(entry: dict) -> list[str]:
    """Alles, woran man den Begriff im Text erkennt."""
    return [w for t in entry["texts"].values() for w in (t["name"], t["short"], *t["also"]) if w]


def used(entries: dict[str, dict], text: str) -> set[str]:
    """ids der Begriffe, die im Text vorkommen, auch gebeugt („Releases“, „Kapiteln“)."""
    known: dict[str, set[str]] = {}
    for key, entry in entries.items():
        for word in words(entry):
            known.setdefault(word.lower(), set()).add(key)
    if not known:
        return set()
    names = "|".join(re.escape(w) for w in sorted(known, key=len, reverse=True))
    return {key for m in re.finditer(rf"(?<!\w)({names})(?:e?[ns]|e|er|ern)?(?!\w)", text.lower()) for key in known[m[1]]}


def of_book(c, project: str, book: str, now: dict) -> dict:
    """Was ein Release vom Begriffsmodell festhält: {kinds, verbs, concepts, links}, leer ohne bestätigte Begriffe. now: das Buch.

    Geplantes, Fundstellen und Wörter, die man nicht schreiben soll, gehen nur das Team etwas an und bleiben draußen.
    """
    rows = {sort: {} for sort in MODELS}
    for r in c.execute("SELECT sort, id, data FROM concepts WHERE project = ? AND confirmed = 1 ORDER BY sort, id", (project,)):
        rows[r["sort"]][r["id"]] = json.loads(r["data"])
    known = {k: v for k, v in rows["concept"].items() if not v["planned"]}
    if not known:
        return {}
    for sort, first in FIRST.items():
        rows[sort] = rows[sort] or first
    topics = {t["id"] for t in links.flat(now)}
    here = lambda entry: any(p["source"] == "doku" and p["topic"] in topics for p in entry["places"])   # noqa: E731
    inside = set(known) if book == CORE else used(known, abbreviations.visible(now)) | {k for k, v in known.items() if here(v)}
    own = {r["concept"]: r for r in c.execute("SELECT concept, show, notes FROM concept_books WHERE project = ? AND book = ?", (project, book))}
    shown = []
    for key, entry in known.items():
        mine = own.get(key)
        if key in inside if not mine or mine["show"] is None else mine["show"]:
            notes = json.loads(mine["notes"]) if mine else {}
            shown.append({"id": key, "kind": entry["kind"], "texts": {code: {**{f: t[f] for f in ("name", "short", "also")}, "note": notes.get(code) or t["note"]} for code, t in entry["texts"].items()}})
    ids = {e["id"] for e in shown}
    ways = [{f: v[f] for f in ("source", "verb", "target")} for v in rows["link"].values() if {v["source"], v["target"]} <= ids and not v["planned"] and (book == CORE or v["shared"] or here(v))]
    names = lambda sort, wanted: {k: {code: {f: t[f] for f in ("name", "inverse") if f in t} for code, t in rows[sort][k]["texts"].items()} for k in sorted(wanted) if k in rows[sort]}   # noqa: E731
    return {"kinds": names("kind", {e["kind"] for e in shown}), "verbs": names("verb", {w["verb"] for w in ways}), "concepts": shown, "links": ways} if shown else {}


def glossary(model: dict, code: str = MAIN) -> list[dict]:
    """[{name, short, note, links}] nach Namen, links als Sätze: „nutzt Datenbank“, „wird genutzt von Server“. Dasselbe in static/js/lists.js."""
    names = {e["id"]: (e["texts"].get(code) or e["texts"][MAIN])["name"] for e in model.get("concepts", [])}
    ways: dict[str, list[str]] = {}
    for x in model.get("links", []):
        texts = model["verbs"].get(x["verb"], {})
        verb = texts.get(code) or texts.get(MAIN) or {"name": x["verb"]}
        ways.setdefault(x["source"], []).append(f"{verb['name']} {names[x['target']]}")
        if verb.get("inverse"):
            ways.setdefault(x["target"], []).append(f"{verb['inverse']} {names[x['source']]}")
    found = [{"name": names[e["id"]], "short": (e["texts"].get(code) or e["texts"][MAIN])["short"], "note": (e["texts"].get(code) or e["texts"][MAIN])["note"], "links": ways.get(e["id"], [])} for e in model.get("concepts", [])]
    return sorted(found, key=lambda e: e["name"].lower())


def read(c, account: dict, project: str, book: str) -> dict:
    """Das Modell, wie dieses Buch es zeigt. Das Buch ist die Rollengrenze: Ein Konto sieht nur Fundstellen aus Büchern, die es lesen darf."""
    books.require(c, account, project, book, books.COMMENT)
    levels = books.levels(c, account, project)
    now, templates = books.working(c, project, book), books.templates(c, project)
    topics = {t["id"]: b for b, template in templates.items() for t in links.flat(template)}
    master, core, edit = levels.get(CORE, 0) >= books.EDIT, book == CORE, levels[book] >= books.EDIT
    rows = entries(c, project)
    own = {r["concept"]: r for r in c.execute("SELECT * FROM concept_books WHERE project = ? AND book = ?", (project, book))}

    def places(entry: dict) -> list[dict]:
        if entry["places"]:
            return [p for p in entry["places"] if (levels.get(topics.get(p["topic"]), 0) >= books.COMMENT if p["source"] == "doku" else levels.get(CORE, 0) >= books.COMMENT)]
        return []

    def here(entry: dict) -> bool:
        return any(p["source"] == "doku" and topics.get(p["topic"]) == book for p in entry["places"])

    open_to = {k: v for k, v in rows["concept"].items() if v["confirmed"] or master and core}
    inside = set(open_to) if core else used(open_to, abbreviations.visible(now)) | {k for k, v in open_to.items() if here(v)}
    shown, hidden = [], []
    for key, entry in open_to.items():
        mine = own.get(key)
        visible = key in inside if not mine or mine["show"] is None else bool(mine["show"])
        item = {"id": key, **entry, "places": places(entry), "notes": json.loads(mine["notes"]) if mine else {}, "show": None if not mine or mine["show"] is None else bool(mine["show"])}
        if visible:
            shown.append(item)
        elif edit and (master or mine and mine["show"] is not None):   # Begriffe, die das Buch nicht kennt, sieht nur, wer auch das Hauptbuch pflegt
            hidden.append(item)
    ids = {e["id"] for e in shown}
    kinds = {e["kind"] for e in shown} if not edit else set(rows["kind"])
    return {"languages": LANGUAGES, "kinds": [{"id": k, **v} for k, v in rows["kind"].items() if k in kinds],
            "verbs": [{"id": k, **v} for k, v in rows["verb"].items()], "concepts": shown, "hidden": hidden,
            "links": [{"id": k, **v, "places": places(v)} for k, v in rows["link"].items()
                      if v["source"] in ids and v["target"] in ids and (master if core and not v["confirmed"] else v["confirmed"]) and (core or v["shared"] or here(v))],
            "can": {"model": master, "book": edit}}


# ---------- Schreiben ----------
def _master(c, account: dict, project: str) -> None:
    books.project_row(c, project)
    books.require(c, account, project, CORE, books.EDIT)


def _put(c, project: str, sort: str, key: str, data: dict, confirmed: bool, who: str | None) -> None:
    c.execute("INSERT INTO concepts (project, sort, id, data, confirmed, who, at) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (project, sort, id) DO UPDATE SET "
              "data = excluded.data, confirmed = excluded.confirmed, who = excluded.who, at = excluded.at, rev = rev + 1",
              (project, sort, key, db.dumps(data), confirmed, who, db.now()))


def _keep_first(c, project: str) -> None:
    """Vor der ersten eigenen Änderung die Anfangsarten wirklich speichern, sonst verschwänden sie."""
    for sort, first in FIRST.items():
        if not c.execute("SELECT 1 FROM concepts WHERE project = ? AND sort = ? LIMIT 1", (project, sort)).fetchone():
            for key, data in first.items():
                _put(c, project, sort, key, data, True, None)


def _check(rows: dict, sort: str, key: str, data: dict) -> None:
    """Zeigt der Eintrag nur auf Arten und Begriffe, die es gibt?"""
    for field, where in {"concept": (("kind", "kind"),), "link": (("verb", "verb"), ("source", "concept"), ("target", "concept"))}.get(sort, ()):
        if data[field] not in rows[where]:
            raise books.Conflict(f"„{key}“ verweist auf „{data[field]}“, das gibt es im Begriffsmodell nicht.")


def save(c, account: dict, project: str, sort: str, key: str, body: BaseModel, rev: int) -> dict:
    """Anlegen (rev 0) oder ändern. Was eine Person schreibt, gilt als bestätigt."""
    _master(c, account, project)
    _keep_first(c, project)
    rows, data = entries(c, project), body.model_dump()
    there = rows[sort].get(key)
    if (there["rev"] if there else 0) != rev:
        raise books.Conflict("Jemand anderes hat diesen Eintrag inzwischen geändert. Bitte neu laden.")
    if not there and len(rows[sort]) >= MOST[sort]:
        raise books.Conflict(f"Das Begriffsmodell ist voll. Mehr als {MOST[sort]} Einträge dieser Sorte gehen nicht.")
    _check(rows, sort, key, data)
    if there and "places" in data:   # Fundstellen kommen aus dem Einlesen. Die Oberfläche zeigt nur erlaubte, darum nie zurückschreiben
        data["places"] = there["places"]
    _put(c, project, sort, key, data, True, account["id"])
    return {"rev": rev + 1}


def slug(name: str) -> str:
    plain = name.lower().translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}))
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:50].strip("-") or "begriff"


def also(c, account: dict, project: str, key: str, word: str) -> None:
    """Ein Synonym in der Hauptsprache ergänzen. Der Rest des Eintrags bleibt, auch ob er bestätigt ist."""
    _master(c, account, project)
    entry = entries(c, project)["concept"].get(key)
    if not entry:
        raise books.NotFound("Diesen Begriff gibt es nicht mehr.")
    text = entry["texts"][MAIN]
    if word.lower() not in {w.lower() for w in (text["name"], *text["also"])}:
        if len(text["also"]) >= 20:
            raise books.Conflict("Dieser Begriff hat schon 20 Synonyme, mehr gehen nicht.")
        text["also"].append(word)
        _put(c, project, "concept", key, {k: v for k, v in entry.items() if k not in ("confirmed", "rev")}, entry["confirmed"], account["id"])


def remove(c, account: dict, project: str, sort: str, key: str) -> None:
    _master(c, account, project)
    _keep_first(c, project)
    rows = entries(c, project)
    if key not in rows[sort]:
        raise books.NotFound("Diesen Eintrag gibt es nicht mehr.")
    uses = {"kind": ("concept", "kind"), "verb": ("link", "verb")}.get(sort)
    count = sum(e[uses[1]] == key for e in rows[uses[0]].values()) if uses else 0
    if count:
        raise books.Conflict(f"Wird noch {count} Mal verwendet. Bitte erst dort ändern.")
    gone = [(project, sort, key)]
    if sort == "concept":
        gone += [(project, "link", k) for k, v in rows["link"].items() if key in (v["source"], v["target"])]
        c.execute("DELETE FROM concept_books WHERE project = ? AND concept = ?", (project, key))
    c.executemany("DELETE FROM concepts WHERE project = ? AND sort = ? AND id = ?", gone)


def confirm(c, account: dict, project: str, concepts: list[str], relations: list[str]) -> None:
    """Vorschläge bestätigen. Eine Beziehung zählt erst, wenn auch ihre beiden Begriffe bestätigt sind."""
    _master(c, account, project)
    for sort, keys in (("concept", concepts), ("link", relations)):
        c.executemany("UPDATE concepts SET confirmed = 1, who = ?, at = ?, rev = rev + 1 WHERE project = ? AND sort = ? AND id = ? AND confirmed = 0",
                      [(account["id"], db.now(), project, sort, key) for key in keys])


def in_book(c, account: dict, project: str, concept: str, book: str, show: bool | None, notes: dict[str, str]) -> None:
    """Ausblenden (show False), dazunehmen (True) oder von selbst (None), dazu eine eigene Erklärung je Sprache."""
    books.project_row(c, project)
    books.require(c, account, project, book, books.EDIT)
    seen = read(c, account, project, book)
    if concept not in {e["id"] for e in [*seen["concepts"], *seen["hidden"]]}:
        raise books.NotFound("Diesen Begriff gibt es in diesem Buch nicht.")
    notes = {k: v for k, v in notes.items() if k in LANGUAGES and v}
    if show is None and not notes:
        c.execute("DELETE FROM concept_books WHERE project = ? AND concept = ? AND book = ?", (project, concept, book))
    else:
        c.execute("INSERT OR REPLACE INTO concept_books (project, concept, book, show, notes) VALUES (?, ?, ?, ?, ?)", (project, concept, book, show, db.dumps(notes)))


# ---------- Einlesen ----------
# In der Datei heißen die Felder deutsch
FIELDS = {"arten": "kind", "beziehungsarten": "verb", "begriffe": "concept", "beziehungen": "link", "texte": "texts", "beschreibung": "note", "umkehrung": "inverse",
          "kurz": "short", "synonyme": "also", "vermeiden": "avoid", "erklaerung": "note", "erklaerung_je_buch": "books", "art": "kind", "von": "source", "nach": "target",
          "bemerkung": "note", "fundstellen": "places", "quelle": "source", "abschnitt": "topic", "datei": "file", "zeile": "line", "zitat": "quote"}


def _english(value, fields: dict = FIELDS):
    if isinstance(value, list):
        return [_english(v, fields) for v in value]
    if isinstance(value, dict):
        return {fields.get(k, k): _english(v, fields | {"art": "verb"} if k == "beziehungen" else fields) for k, v in value.items()}
    return value


def parse(raw: bytes) -> File:
    try:
        return File.model_validate(_english(json.loads(raw)))
    except (ValueError, RecursionError) as exc:   # auch ValidationError und falsche Zeichen
        if not isinstance(exc, ValidationError):
            raise FileError("Das ist keine lesbare JSON-Datei.") from None
        first = exc.errors(include_url=False, include_input=False)[0]
        where = ".".join(str(p) for p in first["loc"])
        raise FileError(f"Das ist kein lesbares Begriffsmodell. Erster Fehler bei „{where or 'Anfang der Datei'}“: {first['msg']}") from None


def load(c, account: dict, project: str, file: File) -> dict:
    """Als Vorschläge übernehmen: {new, changed, same, kept}. kept: Was eine Person bestätigt oder geändert hat, bleibt, wie es ist."""
    _master(c, account, project)
    touched = {(r["sort"], r["id"]) for r in c.execute("SELECT sort, id FROM concepts WHERE project = ? AND who IS NOT NULL", (project,))}
    rows, count = entries(c, project), dict.fromkeys(("new", "changed", "same", "kept"), 0)
    stored = {(r["sort"], r["id"]): json.loads(r["data"]) for r in c.execute("SELECT sort, id, data FROM concepts WHERE project = ?", (project,))}
    todo = [(sort, item) for sort in MODELS for item in getattr(file, sort)]
    for sort in MODELS:
        ids = [item.id for item in getattr(file, sort)]
        if len(ids) != len(set(ids)):
            raise FileError(f"Eine id kommt doppelt vor: „{next(i for i in ids if ids.count(i) > 1)}“.")
        if len(set(ids) | {i for s, i in stored if s == sort}) > MOST[sort]:
            raise FileError(f"Mehr als {MOST[sort]} Einträge einer Sorte gehen nicht.")
        rows[sort] |= dict.fromkeys(ids)
    known_books = books.templates(c, project)
    for sort, item in todo:
        plain = MODELS[sort].model_validate(item.model_dump(exclude={"id", "status"}) | ({"planned": item.status == "geplant"} if sort in ("concept", "link") else {})).model_dump()
        if sort == "link":
            plain["shared"] = False   # Was die anderen Bücher zeigen, entscheidet eine Person
        _check(rows, sort, item.id, plain)
        old = stored.get((sort, item.id))
        state = "new" if old is None else "same" if old == plain else "kept" if (sort, item.id) in touched else "changed"
        count[state] += 1
        if state in ("new", "changed"):
            _put(c, project, sort, item.id, plain, sort in FIRST, None)
        if sort == "concept" and state != "kept":
            notes: dict[str, dict] = {}
            for code, text in item.texts.items():
                for book, note in text.books.items():
                    if note and book in known_books:
                        notes.setdefault(book, {})[code] = note
            for book, by_language in notes.items():   # nur, wo es noch nichts Eigenes gibt
                c.execute("INSERT OR IGNORE INTO concept_books (project, concept, book, notes) VALUES (?, ?, ?, ?)", (project, item.id, book, db.dumps(by_language)))
    return count

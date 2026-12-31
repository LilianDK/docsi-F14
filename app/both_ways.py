"""Deutsch und Englisch gleichwertig: Änderungen am Englischen zurück ins Original, Kommentare in beiden Sprachen, Herkunft jeder Übersetzung.

Bücher: Wer eine Übersetzung ändert, kann das Original mitziehen lassen (Tabelle rewrites). Die KI überträgt die Änderung ins Deutsche, der
geänderte Absatz wird wie jede Änderung über books.save_topic() gespeichert. Die englische Fassung gilt danach als geprüft und gehört zum
neuen Wortlaut. Deshalb löst eine Übersetzung nie eine weitere aus. Kommentare: Der Text bleibt, wie er geschrieben wurde, daneben steht eine
Übersetzung zum Lesen (Tabelle comment_languages). translate.py ruft next_rewrite() auf, work.py ruft comments_later() auf.
"""
import asyncio
import hashlib
import json
import logging
import re

import books
import database as db
import languages
import links
import llm
import translate
from api.common import LLM_ERRORS

SOURCE = languages.OTHERS[0]
VERSION = hashlib.sha256(llm.prompts.TRANSLATE_PROMPT.encode()).hexdigest()[:8]   # Fassung der Anweisung, ändert sich mit ihr
ROUND = 20        # so viele Kommentare auf einmal
_task: asyncio.Task | None = None
_log = logging.getLogger("uvicorn.error")   # nur wie, nie was: Das Protokoll des Servers lesen womöglich mehr Leute als das Buch
_NO = re.compile(r"\b(?:not|never|no|cannot|without|neither|nor)\b|n't\b", re.I)
_NO_GERMAN = re.compile(r"\b(?:nicht|nie|niemals|kein\w*|ohne|weder|un(?!ter|ser)\w{4,}|verboten)\b", re.I)


# ---------- Herkunft ----------
def note(c, project: str, book: str, topic: str, source: str, target: str, before: str, after: str, model: str, who: str) -> None:
    """Eine Zeile der Herkunft. Ohne Modell hat die Person selbst übersetzt."""
    c.execute("INSERT INTO translation_log (project, book, topic, source, target, original, text, model, prompt, who, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
              (project, book, topic, source, target, before, after, model, VERSION if model else "", who, db.now()))
    if model:
        _log.info("translation %s->%s model=%s prompt=%s source=%s", source, target, model, VERSION, translate.key(before)[:12])


def log(c, account: dict, project: str, book: str, lang: str, topic: str, most: int = 100) -> list[dict]:
    """Herkunft der Übersetzungen eines Abschnitts, neueste zuerst."""
    books.require(c, account, project, book, books.EDIT)
    people = {r["id"]: r["name"] for r in c.execute("SELECT id, name FROM accounts")}
    rows = c.execute("SELECT * FROM translation_log WHERE project = ? AND book = ? AND topic = ? AND ? IN (source, target) ORDER BY id DESC LIMIT ?", (project, book, topic, lang, most))
    return [{**{k: r[k] for k in ("source", "target", "original", "text", "model", "prompt", "at")}, "who": people.get(r["who"], "")} for r in rows]


# ---------- Bücher: vom Englischen zurück ins Original ----------
def saved_topics(c, project: str, book: str) -> list[dict]:
    """Die Abschnitte des Buchs, wie sie gespeichert sind. Überschriften aus der Vorlage und das Deckblatt gehören nicht dazu."""
    known = {t["id"] for t in links.flat(books.templates(c, project).get(book, {"chapters": []}))}
    return [{**r, "tables": json.loads(r["tables"])} for r in map(dict, c.execute("SELECT id, title, text, tables, rev FROM topics WHERE project = ?", (project,))) if r["id"] in known]


def changeable(topics: list[dict]) -> set[str]:
    """Kennungen der Stücke, deren Original sich hier ändern lässt."""
    found = set()
    for t in topics:
        translate.own(t, lambda text: found.add(translate.key(text)) or text)
    return found


def order(c, account: dict, project: str, book: str, lang: str, piece: str, text: str) -> bool:
    """Vor dem Speichern der Übersetzung: Auch das Original soll sich ändern. Mehrere Änderungen hintereinander sind eine. False: nichts zu tun."""
    row = c.execute("SELECT source, text, status, note, old, who, at FROM translations WHERE project = ? AND book = ? AND lang = ? AND key = ?", (project, book, lang, piece)).fetchone()
    there = c.execute("SELECT before FROM rewrites WHERE project = ? AND book = ? AND lang = ? AND key = ?", (project, book, lang, piece)).fetchone()
    if there and json.loads(there["before"])["text"] == text:
        drop(c, project, book, lang, piece)   # zurückgenommen
        return False
    if not row or row["status"] == "failed" or row["text"] == text and not there:
        return False   # erste eigene Übersetzung oder nur bestätigt: Das Original stimmt schon
    if piece not in changeable(saved_topics(c, project, book)):
        raise books.Conflict("Das Original kommt aus der Vorlage oder vom Deckblatt. Bitte dort ändern.")
    c.execute("INSERT INTO rewrites (project, book, lang, key, source, text, before, who, at) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9) "
              "ON CONFLICT DO UPDATE SET text = ?6, status = 'waiting', who = ?8, at = ?9",
              (project, book, lang, piece, row["source"], text, db.dumps(dict(row)), account["id"], db.now()))
    return True


def drop(c, project: str, book: str, lang: str, piece: str) -> None:
    c.execute("DELETE FROM rewrites WHERE project = ? AND book = ? AND lang = ? AND key = ?", (project, book, lang, piece))


def states(c, project: str, book: str, lang: str) -> dict[str, str]:
    return {r["key"]: r["status"] for r in c.execute("SELECT key, status FROM rewrites WHERE project = ? AND book = ? AND lang = ?", (project, book, lang))}


def waiting() -> list[str]:
    with db.read() as c:
        return [r["project"] for r in c.execute("SELECT DISTINCT r.project FROM rewrites r JOIN projects p ON p.id = r.project WHERE r.status = 'waiting' AND p.removed IS NULL")]


def next_rewrite(project: str) -> dict | None:
    with db.read() as c:
        row = c.execute("SELECT * FROM rewrites WHERE project = ? AND status = 'waiting' ORDER BY at", (project,)).fetchone()
        if not row:
            return None
        title = (books.templates(c, project).get(row["book"]) or {"title": ""})["title"]
        return {**dict(row), "before": json.loads(row["before"]), "title": title, "names": {b: a for a, b in translate.names(c, project, row["lang"]).items()}}


def _missing(source: str, text: str) -> bool:
    """Fehlt im Deutschen etwas, was im Englischen steht? Das Original ist zu wichtig, um es dann trotzdem zu ändern."""
    return bool(translate.problems(source, text) or _NO.search(source) and not _NO_GERMAN.search(text))


async def rewrite(todo: dict) -> None:
    """Fragt die KI und ändert das Original. Ist sie nicht erreichbar, bleibt der Auftrag stehen und der Fehler geht nach oben."""
    settings, text = llm.settings(), ""
    for _ in range(2):
        try:
            text = await _ask(todo["title"], "", todo["text"], todo["lang"], languages.MAIN, {"source": todo["before"]["text"], "text": todo["source"]}, todo["names"], settings)
        except llm.LLMAnswerError:
            continue
        if text and not translate.broken(todo["text"], text) and not _missing(todo["text"], text) and len(text) <= translate.MOST:
            break
        text = ""
    await asyncio.to_thread(_apply, todo, text, settings.model)


async def _ask(book: str, title: str, text: str, source: str, target: str, old: dict | None, names: dict[str, str], settings) -> str:
    batch = [{"source": text, "old": old}]
    said = await llm.ask("llm-translate", llm.translate_messages(book, title, target, batch, translate.fixed(batch, names), source), settings, language=target)
    return translate.answer(said["text"]).get(1, "")


def _apply(todo: dict, text: str, model: str) -> None:
    project, book, lang, piece = todo["project"], todo["book"], todo["lang"], todo["key"]
    with db.write() as c:
        now = c.execute("SELECT text, who FROM rewrites WHERE project = ? AND book = ? AND lang = ? AND key = ? AND status = 'waiting'", (project, book, lang, piece)).fetchone()
        if not now or now["text"] != todo["text"]:
            return   # inzwischen zurückgezogen oder noch einmal geändert
        account = c.execute("SELECT id, admin FROM accounts WHERE id = ? AND active = 1", (now["who"],)).fetchone()
        account = account and {**account, "admin": bool(account["admin"])}
        there = [(t, new) for t in saved_topics(c, project, book) if (new := translate.own(t, lambda s: text if translate.key(s) == piece else s)) != t]
        if not text or not account or books.levels(c, account, project).get(book, 0) < books.EDIT or not there and text != todo["source"]:
            c.execute("UPDATE rewrites SET status = 'failed' WHERE project = ? AND book = ? AND lang = ? AND key = ?", (project, book, lang, piece))
            return
        drop(c, project, book, lang, piece)
        for t, new in there:
            books.save_topic(c, account, project, t["id"], new["title"], new["text"], new["tables"], t["rev"])
            note(c, project, book, t["id"], lang, languages.MAIN, todo["text"], text, model, account["id"])
        if not there:
            return   # im Deutschen ändert sich nichts
        # Die englische Fassung gehört jetzt zum neuen Wortlaut, zum alten gehört wieder die frühere
        old = todo["before"]
        c.execute("UPDATE translations SET text = ?, status = ?, note = ?, old = ?, who = ?, at = ? WHERE project = ? AND book = ? AND lang = ? AND key = ?",
                  (old["text"], old["status"], old["note"], old["old"], old["who"], old["at"], project, book, lang, piece))
        c.execute("INSERT OR REPLACE INTO translations (project, book, lang, key, source, text, status, note, old, who, at) VALUES (?, ?, ?, ?, ?, ?, 'checked', '', ?, ?, ?)",
                  (project, book, lang, translate.key(text), text, todo["text"], db.dumps({"source": todo["source"], "text": old["text"], "checked": old["status"] == "checked"}), account["id"], db.now()))
        c.execute("UPDATE book_languages SET problem = '' WHERE project = ? AND book = ? AND lang = ?", (project, book, lang))


# ---------- Kommentare ----------
def _sentence(text: str) -> bool:
    """Kurze Einwürfe wie „ok“ oder „siehe #12“ sind in beiden Sprachen gleich."""
    return len(re.findall(r"[^\W\d_]{2,}", text)) >= 3


def new_comment(c, comment: str, lang: str, text: str) -> None:
    c.execute("INSERT INTO comment_languages (comment, lang, status) VALUES (?, ?, ?)", (comment, lang, "waiting" if _sentence(text) else "same"))


def of_comments(c, project: str) -> dict[str, dict]:
    """{Kommentar: {language, translated}} für die Oberfläche. Ohne Eintrag stammt ein Kommentar von früher und gilt als deutsch."""
    return {r["comment"]: {"language": r["lang"], "translated": {k: r[k] for k in ("status", "text", "model", "prompt", "at")}}
            for r in c.execute("SELECT l.* FROM comment_languages l JOIN comments k ON k.id = l.comment WHERE k.project = ?", (project,))}


def _open_comments() -> list[dict]:
    with db.read() as c:
        rows = c.execute("SELECT k.id, k.text, k.project, COALESCE(l.lang, ?) AS lang FROM comments k JOIN projects p ON p.id = k.project LEFT JOIN comment_languages l ON l.comment = k.id "
                         "WHERE p.removed IS NULL AND (l.status = 'waiting' OR l.comment IS NULL AND k.done = 0) ORDER BY k.at LIMIT ?", (languages.MAIN, ROUND)).fetchall()
        return [{**r, "names": translate.names(c, r["project"], languages.OTHERS[0])} for r in rows]


def _keep(comment: dict, status: str, text: str, model: str) -> None:
    with db.write() as c:
        if c.execute("SELECT 1 FROM comments WHERE id = ?", (comment["id"],)).fetchone():   # inzwischen gelöscht?
            c.execute("INSERT OR REPLACE INTO comment_languages (comment, lang, status, text, model, prompt, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (comment["id"], comment["lang"], status, text, model, VERSION if model else "", db.now()))


async def _comments() -> None:
    while found := await asyncio.to_thread(_open_comments):
        for comment in found:
            text, source = comment["text"], comment["lang"]
            if not _sentence(text):
                await asyncio.to_thread(_keep, comment, "same", "", "")
                continue
            target, settings = next(code for code in languages.LANGUAGES if code != source), llm.settings()
            names = comment["names"] if source == languages.MAIN else {b: a for a, b in comment["names"].items()}
            try:
                said = await _ask("Kommentare", "", text, source, target, None, names, settings)
            except llm.LLMAnswerError:
                said = ""
            except LLM_ERRORS:
                return   # nicht erreichbar: work.py versucht es wieder
            said = "" if len(said) > 3 * len(text) + 40 else said
            await asyncio.to_thread(_keep, comment, "done" if said else "failed", said, settings.model if said else "")
            if said:
                _log.info("translation comment %s->%s model=%s prompt=%s source=%s", source, target, settings.model, VERSION, translate.key(text)[:12])


def comments_later() -> None:
    global _task
    if _task is None or _task.done():
        _task = asyncio.create_task(_comments())

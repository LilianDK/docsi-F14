"""Sprachen der Dokumentation, für alle Projekte und Bücher. Die erste ist die Hauptsprache, in ihr wird geschrieben.

say() übersetzt die festen Wörter eines Exports („Tabelle“, „Inhalt“) in die Sprache, die speaking() gerade eingestellt hat.
"""
from contextlib import contextmanager
from contextvars import ContextVar

LANGUAGES = {"de": "Deutsch", "en": "Englisch"}
MAIN = next(iter(LANGUAGES))
OTHERS = tuple(LANGUAGES)[1:]

WORDS = {"en": {
    "Tabelle": "Table", "Abbildung": "Figure", "Tabellen": "Tables", "Abbildungen": "Figures", "Abkürzungen": "Abbreviations", "Begriffe": "Terms", "Verzeichnisse": "Indexes",
    "Noch kein Text.": "No text yet.", "Bild ohne Beschreibung": "Image without description", "fehlt": "is missing",
    "Stand": "Status", "Zielgruppe": "Audience", "Organisation": "Organisation", "Ansprechpartner": "Contact", "Vertraulichkeit": "Confidentiality",
    "Änderungen gegenüber Release": "Changes since release", "Keine Änderungen an den Abschnitten": "No changes to the sections",
    "Das Deckblatt wurde geändert.": "The cover was changed.", "Das Layout wurde geändert.": "The layout was changed.", "Das Abkürzungsverzeichnis wurde geändert.": "The list of abbreviations was changed.",
    "Das Begriffsmodell wurde geändert.": "The concept model was changed.", "Das Buch hieß vorher": "The book was previously called", "Hieß vorher": "Previously called",
    "entfernt": "removed", "neu": "new", "Neu": "New", "Geändert": "Changed", "Umbenannt": "Renamed", "Verschoben": "Moved", "Nur neue Nummer": "Only a new number", "Entfallen": "Removed"}}
_now: ContextVar[str] = ContextVar("language", default=MAIN)


@contextmanager
def speaking(code: str):
    token = _now.set(code)
    try:
        yield
    finally:
        _now.reset(token)


def say(text: str) -> str:
    return WORDS.get(_now.get(), {}).get(text, text)


def current() -> str:
    return _now.get()

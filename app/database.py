"""Datenbank: eine SQLite-Datei im Datenordner. Schreibzugriffe laufen nacheinander, die App läuft mit genau einem Prozess."""
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
  id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, password TEXT NOT NULL,
  animal TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1, created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audiences (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, position INTEGER NOT NULL, removed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, created TEXT NOT NULL, inventory TEXT NOT NULL,
  removed TEXT, remover TEXT);   -- removed: Zeitpunkt, seit dem das Projekt im Papierkorb liegt
CREATE TABLE IF NOT EXISTS access (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, account TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  book TEXT NOT NULL, level INTEGER NOT NULL, PRIMARY KEY (project, account, book));
CREATE TABLE IF NOT EXISTS topics (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, id TEXT NOT NULL,
  title TEXT NOT NULL, text TEXT NOT NULL, tables TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY (project, id));
-- Eigener Aufbau eines Buchs, siehe outline.py. own: selbst angelegte Abschnitte, auch herausgenommene. Ohne Zeile gilt die Vorlage
CREATE TABLE IF NOT EXISTS layouts (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL,
  settings TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY (project, book));
CREATE TABLE IF NOT EXISTS layout_templates (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, settings TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL);
-- Mitgelieferte Projekte, die schon einmal angelegt oder übergangen wurden, siehe packages.py
CREATE TABLE IF NOT EXISTS packages (name TEXT PRIMARY KEY, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS outlines (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL,
  tree TEXT NOT NULL, own TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY (project, book));
-- Softwarebestandteile, siehe sbom.py. current: der Stand für die Working Version, ältere bleiben für Releases
CREATE TABLE IF NOT EXISTS sboms (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, id TEXT NOT NULL, name TEXT NOT NULL, file BLOB NOT NULL, items TEXT NOT NULL,
  note TEXT NOT NULL, current INTEGER NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (project, id));
CREATE TABLE IF NOT EXISTS covers (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL,
  settings TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY (project, book));
CREATE TABLE IF NOT EXISTS images (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL, id TEXT NOT NULL,
  type TEXT NOT NULL, data BLOB NOT NULL, released INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (project, book, id));
CREATE TABLE IF NOT EXISTS comments (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, topic TEXT NOT NULL,
  parent TEXT REFERENCES comments(id) ON DELETE CASCADE, text TEXT NOT NULL, who TEXT NOT NULL, at TEXT NOT NULL,
  done INTEGER NOT NULL DEFAULT 0, anchor TEXT);
CREATE TABLE IF NOT EXISTS releases (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL, n INTEGER NOT NULL,
  at TEXT NOT NULL, note TEXT NOT NULL, who TEXT NOT NULL,
  content TEXT NOT NULL, look TEXT NOT NULL, changes TEXT NOT NULL, UNIQUE (project, book, n));
-- Schreibhilfe: Vektoren der Absätze (hash = Text ohne Auszeichnung) und was ein Konto ausgeblendet hat
CREATE TABLE IF NOT EXISTS vectors (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, model TEXT NOT NULL, hash TEXT NOT NULL, data BLOB NOT NULL,
  PRIMARY KEY (project, model, hash));
-- Prüfung vor dem Release: ähnliche Absätze je Buch für einen Stand, dazu Urteil der KI und Begründung je Punkt (key = genau dieser Wortlaut)
CREATE TABLE IF NOT EXISTS checks (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL, stand TEXT NOT NULL, model TEXT NOT NULL, pairs TEXT NOT NULL,
  PRIMARY KEY (project, book));
CREATE TABLE IF NOT EXISTS check_notes (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL, key TEXT NOT NULL, verdict TEXT NOT NULL DEFAULT 'null',
  reason TEXT NOT NULL DEFAULT '', who TEXT NOT NULL DEFAULT '', at TEXT NOT NULL DEFAULT '', PRIMARY KEY (project, book, key));
-- Initial befüllen: ein Auftrag je Abschnitt. sources: Abschnitte der vollständigen Dokumentation, aus denen der Text stammt. checked: wann ihn jemand geprüft hat
CREATE TABLE IF NOT EXISTS fills (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL, topic TEXT NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  sources TEXT NOT NULL DEFAULT '[]', checked TEXT, who TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (project, topic));
-- Aufgaben, siehe tasks.py. marks: bis zu welchem Stand (base) die Änderungen eines Abschnitts erledigt und bis zu welchem (seen) sie verglichen sind
CREATE TABLE IF NOT EXISTS marks (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, topic TEXT NOT NULL, base TEXT NOT NULL, since TEXT NOT NULL, seen TEXT NOT NULL, at TEXT NOT NULL,
  PRIMARY KEY (project, topic));
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, source TEXT NOT NULL, book TEXT NOT NULL, topic TEXT NOT NULL,
  changes TEXT NOT NULL, spot TEXT NOT NULL, note TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', reason TEXT NOT NULL DEFAULT '', who TEXT, made TEXT NOT NULL, at TEXT);
-- Übersetzungen, siehe translate.py. key: Wortlaut des Originals. status: machine, checked, failed. old: Übersetzung des vorigen Wortlauts
CREATE TABLE IF NOT EXISTS book_languages (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL, lang TEXT NOT NULL, paused INTEGER NOT NULL DEFAULT 0,
  urgent INTEGER NOT NULL DEFAULT 1, problem TEXT NOT NULL DEFAULT '', who TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (project, book, lang));
CREATE TABLE IF NOT EXISTS translations (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, book TEXT NOT NULL, lang TEXT NOT NULL, key TEXT NOT NULL, source TEXT NOT NULL, text TEXT NOT NULL,
  status TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', old TEXT NOT NULL DEFAULT 'null', who TEXT NOT NULL, at TEXT NOT NULL, PRIMARY KEY (project, book, lang, key));
CREATE TABLE IF NOT EXISTS hidden_hints (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, account TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  topic TEXT NOT NULL, key TEXT NOT NULL, PRIMARY KEY (project, account, topic, key));
-- Wortliste: welches Wort gilt und welche dafür nicht (eins je Zeile). Mit Kurzform steht es im Abkürzungsverzeichnis, note erklärt es
CREATE TABLE IF NOT EXISTS terms (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, id TEXT NOT NULL, word TEXT NOT NULL, avoid TEXT NOT NULL,
  short TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', PRIMARY KEY (project, id));
-- Einstellungen, die Administratoren in der App ändern, siehe rag.py
CREATE TABLE IF NOT EXISTS app_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
-- Vektoren der Stellen für „Buch fragen“
CREATE TABLE IF NOT EXISTS chunk_vectors (project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, model TEXT NOT NULL, hash TEXT NOT NULL, data BLOB NOT NULL, PRIMARY KEY (project, model, hash));
-- Verbindung zu GitLab oder GitHub. token verlässt den Server nie, siehe repos.py
CREATE TABLE IF NOT EXISTS repos (
  project TEXT PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE, kind TEXT NOT NULL, url TEXT NOT NULL, branch TEXT NOT NULL,
  token TEXT NOT NULL, sha TEXT NOT NULL DEFAULT '', at TEXT);
-- Zuletzt gelesener Code (nur Textdateien ohne Zugangsdaten, gepackt), damit der nächste Stand damit verglichen werden kann
CREATE TABLE IF NOT EXISTS sources (project TEXT PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE, files BLOB NOT NULL);
-- Delta-Sheets: ein Blatt je eingelesenem Stand, eine Zeile je Änderung. final hält beim Abschließen alles fest, wie es dann dasteht
CREATE TABLE IF NOT EXISTS sheets (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, n INTEGER NOT NULL, source TEXT NOT NULL, name TEXT NOT NULL,
  before TEXT NOT NULL, after TEXT NOT NULL, commits TEXT NOT NULL, notes TEXT NOT NULL, first INTEGER NOT NULL, skipped INTEGER NOT NULL,
  who TEXT NOT NULL, at TEXT NOT NULL, closer TEXT, closed TEXT, final TEXT, UNIQUE (project, n));
CREATE TABLE IF NOT EXISTS sheet_rows (
  id TEXT PRIMARY KEY, sheet TEXT NOT NULL REFERENCES sheets(id) ON DELETE CASCADE, n INTEGER NOT NULL, key TEXT NOT NULL, kind TEXT NOT NULL,
  change TEXT NOT NULL, title TEXT NOT NULL, says TEXT NOT NULL, detail TEXT NOT NULL, path TEXT NOT NULL, line INTEGER NOT NULL, needs TEXT NOT NULL,
  topic TEXT NOT NULL, slot TEXT, suggestion TEXT NOT NULL, spots TEXT NOT NULL, search TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  data TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open', written TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '', who TEXT, at TEXT);
CREATE TRIGGER IF NOT EXISTS sheets_frozen BEFORE UPDATE ON sheets WHEN OLD.closed IS NOT NULL BEGIN SELECT RAISE(ABORT, 'Abgeschlossene Blätter sind unveränderlich'); END;
CREATE TRIGGER IF NOT EXISTS sheet_rows_frozen BEFORE UPDATE ON sheet_rows WHEN (SELECT closed FROM sheets WHERE id = OLD.sheet) IS NOT NULL
  BEGIN SELECT RAISE(ABORT, 'Abgeschlossene Blätter sind unveränderlich'); END;
-- Begriffsmodell: Arten (kind), Beziehungsarten (verb), Begriffe (concept) und Beziehungen (link), data nach concepts.MODELS.
-- confirmed = 0: Vorschlag, den noch niemand bestätigt hat. who ist leer, solange der Eintrag so ist, wie er eingelesen wurde
CREATE TABLE IF NOT EXISTS concepts (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, sort TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL,
  confirmed INTEGER NOT NULL DEFAULT 0, who TEXT, at TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 1, PRIMARY KEY (project, sort, id));
-- Was ein Buch anders macht: Begriff ausblenden, dazunehmen (show) oder anders erklären (notes, je Sprache)
CREATE TABLE IF NOT EXISTS concept_books (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, concept TEXT NOT NULL, book TEXT NOT NULL,
  show INTEGER, notes TEXT NOT NULL DEFAULT '{}', PRIMARY KEY (project, concept, book));
-- Neue Begriffe, nach denen docsi im Eingang fragt. noise: von der KI ausgesiebt, judged: von ihr geprüft
CREATE TABLE IF NOT EXISTS term_hints (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, key TEXT NOT NULL, word TEXT NOT NULL, book TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', judged INTEGER NOT NULL, data TEXT NOT NULL, who TEXT, at TEXT NOT NULL, UNIQUE (project, key));
-- Eingang: Ergebnisse aus Besprechungen, geschickt von bloodhound. Der Schlüssel dazu liegt nur als Hash hier
CREATE TABLE IF NOT EXISTS inbox_keys (id TEXT PRIMARY KEY, name TEXT NOT NULL, hash TEXT NOT NULL UNIQUE, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS inbox_senders (
  key TEXT NOT NULL REFERENCES inbox_keys(id) ON DELETE CASCADE, project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, PRIMARY KEY (key, project));
CREATE TABLE IF NOT EXISTS inbox (
  id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE, source TEXT NOT NULL, ext TEXT NOT NULL,
  term TEXT NOT NULL, text TEXT NOT NULL, quote TEXT NOT NULL, topic TEXT NOT NULL, date TEXT NOT NULL, meeting TEXT NOT NULL, warning TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', search TEXT NOT NULL DEFAULT 'waiting', note TEXT NOT NULL DEFAULT '', news TEXT, who TEXT, at TEXT NOT NULL,
  UNIQUE (project, source, ext));
-- Verweise von einer Stelle der Working Version auf ein Ergebnis. Eigene Tabelle, damit sie nie in ein Release kommen (siehe books.FROZEN)
CREATE TABLE IF NOT EXISTS inbox_spots (
  id TEXT PRIMARY KEY, entry TEXT NOT NULL REFERENCES inbox(id) ON DELETE CASCADE, book TEXT NOT NULL, topic TEXT NOT NULL,
  kind TEXT NOT NULL, text TEXT NOT NULL, verdict TEXT NOT NULL, sure INTEGER NOT NULL, reason TEXT NOT NULL, suggestion TEXT NOT NULL,
  old TEXT NOT NULL, new TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'found', who TEXT, at TEXT NOT NULL);
-- Releases sind eingefroren: Die Datenbank selbst lehnt Änderungen ab
CREATE TRIGGER IF NOT EXISTS releases_frozen BEFORE UPDATE ON releases BEGIN SELECT RAISE(ABORT, 'Releases sind unveränderlich'); END;
"""

# Spalten, die nach der ersten Version dazukamen: CREATE TABLE IF NOT EXISTS ergänzt sie in einer vorhandenen Datenbank nicht
ADDED = (("terms", "short", "TEXT NOT NULL DEFAULT ''"), ("terms", "note", "TEXT NOT NULL DEFAULT ''"),
         ("sheet_rows", "data", "TEXT NOT NULL DEFAULT ''"), ("projects", "removed", "TEXT"), ("projects", "remover", "TEXT"),
         ("releases", "points", "TEXT NOT NULL DEFAULT '[]'"), ("releases", "translations", "TEXT NOT NULL DEFAULT '{}'"),
         ("audiences", "form", "TEXT NOT NULL DEFAULT ''"))

_ready: set[Path] = set()


def new_id() -> str:
    return secrets.token_hex(16)


def now(days: int = 0, seconds: int = 0) -> str:
    """Zeitpunkt jetzt, oder so viele Tage und Sekunden davor oder danach."""
    return (datetime.now(timezone.utc) + timedelta(days=days, seconds=seconds)).isoformat(timespec="milliseconds")


def _open() -> sqlite3.Connection:
    path = Path(config.DATA_DIR).resolve() / "docsi.db"
    fresh = path not in _ready
    if fresh:
        path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=15, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    if fresh:
        connection.executescript(SCHEMA)
        for table, column, kind in ADDED:
            if column not in {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
        _ready.add(path)
    return connection


@contextmanager
def read():
    connection = _open()
    try:
        connection.execute("BEGIN")   # alle Abfragen sehen denselben Stand
        yield connection
    finally:
        connection.close()


@contextmanager
def write():
    """Alles oder nichts: Bei einem Fehler wird die ganze Änderung zurückgenommen."""
    connection = _open()
    try:
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.execute("COMMIT")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
    finally:
        connection.close()


def dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)

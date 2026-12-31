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
  id TEXT PRIMARY KEY,  -- Kennung des Kontos
  name TEXT NOT NULL UNIQUE COLLATE NOCASE,  -- Name des Kontos
  password TEXT NOT NULL,  -- Salt und Hash des Passworts
  animal TEXT NOT NULL,  -- Tier, das als Bild für das Konto steht
  admin INTEGER NOT NULL DEFAULT 0,  -- 1 = darf verwalten
  active INTEGER NOT NULL DEFAULT 1,  -- 0 = gesperrt
  created TEXT NOT NULL  -- Zeitpunkt, zu dem das Konto angelegt wurde
);
CREATE TABLE IF NOT EXISTS sessions (
  token TEXT PRIMARY KEY,  -- Hash des Sitzungsschlüssels aus dem Cookie
  account TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,  -- angemeldetes Konto
  expires TEXT NOT NULL  -- Zeitpunkt, zu dem die Anmeldung abläuft
);
CREATE TABLE IF NOT EXISTS audiences (
  id TEXT PRIMARY KEY,  -- Kennung der Zielgruppe
  name TEXT NOT NULL,  -- Name der Zielgruppe
  description TEXT NOT NULL,  -- wer die Zielgruppe ist und was sie braucht
  position INTEGER NOT NULL,  -- Platz in der Reihenfolge
  removed INTEGER NOT NULL DEFAULT 0  -- 1 = gelöscht, Bücher und Releases kennen sie noch
);
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,  -- Kennung des Projekts
  name TEXT NOT NULL,  -- Name des Projekts
  created TEXT NOT NULL,  -- Zeitpunkt, zu dem das Projekt angelegt wurde
  inventory TEXT NOT NULL,  -- Übersicht aus dem gelesenen Code (JSON)
  removed TEXT,  -- Zeitpunkt, seit dem das Projekt im Papierkorb liegt
  remover TEXT  -- Konto, das es in den Papierkorb gelegt hat
);
CREATE TABLE IF NOT EXISTS access (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, für das der Zugriff gilt
  account TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,  -- Konto, das den Zugriff hat
  book TEXT NOT NULL,  -- Buch, für das er gilt
  level INTEGER NOT NULL,  -- 1 = Releases lesen, 2 = lesen und kommentieren, 3 = bearbeiten
  PRIMARY KEY (project, account, book)
);
CREATE TABLE IF NOT EXISTS topics (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  id TEXT NOT NULL,  -- Kennung des Abschnitts
  title TEXT NOT NULL,  -- eigene Überschrift, leer = wie in der Vorlage
  text TEXT NOT NULL,  -- Text des Abschnitts
  tables TEXT NOT NULL,  -- Tabellen des Abschnitts (JSON), siehe tables.py
  who TEXT NOT NULL,  -- Konto, das zuletzt geändert hat
  at TEXT NOT NULL,  -- Zeitpunkt der letzten Änderung
  rev INTEGER NOT NULL,  -- Stand, zählt bei jeder Änderung hoch
  PRIMARY KEY (project, id)
);
-- Eigener Aufbau eines Buchs, siehe outline.py. own: selbst angelegte Abschnitte, auch herausgenommene. Ohne Zeile gilt die Vorlage
CREATE TABLE IF NOT EXISTS layouts (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  settings TEXT NOT NULL,  -- Seitenformat, Farben, Schriften und Bausteine (JSON)
  who TEXT NOT NULL,  -- Konto, das zuletzt geändert hat
  at TEXT NOT NULL,  -- Zeitpunkt der letzten Änderung
  rev INTEGER NOT NULL,  -- Stand, zählt bei jeder Änderung hoch
  PRIMARY KEY (project, book)
);
CREATE TABLE IF NOT EXISTS layout_templates (
  id TEXT PRIMARY KEY,  -- Kennung der Vorlage
  name TEXT NOT NULL,  -- Name der Vorlage
  settings TEXT NOT NULL,  -- Layout ohne Inhalte (JSON)
  who TEXT NOT NULL,  -- Konto, das zuletzt geändert hat
  at TEXT NOT NULL  -- Zeitpunkt der letzten Änderung
);
-- Mitgelieferte Projekte, die schon einmal angelegt oder übergangen wurden, siehe packages.py
CREATE TABLE IF NOT EXISTS packages (
  name TEXT PRIMARY KEY,  -- Name des mitgelieferten Projekts
  at TEXT NOT NULL  -- Zeitpunkt, zu dem es angelegt oder übergangen wurde
);
CREATE TABLE IF NOT EXISTS outlines (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  tree TEXT NOT NULL,  -- Kapitel und Abschnitte in ihrer Reihenfolge (JSON)
  own TEXT NOT NULL,  -- selbst angelegte Abschnitte (JSON)
  who TEXT NOT NULL,  -- Konto, das zuletzt geändert hat
  at TEXT NOT NULL,  -- Zeitpunkt der letzten Änderung
  rev INTEGER NOT NULL,  -- Stand, zählt bei jeder Änderung hoch
  PRIMARY KEY (project, book)
);
-- Softwarebestandteile, siehe sbom.py. current: der Stand für die Working Version, ältere bleiben für Releases
CREATE TABLE IF NOT EXISTS sboms (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  id TEXT NOT NULL,  -- Kennung aus Dateiname und Inhalt
  name TEXT NOT NULL,  -- Name der Datei
  file BLOB NOT NULL,  -- die Datei, wie sie hochgeladen wurde
  items TEXT NOT NULL,  -- gelesene Softwarebestandteile (JSON)
  note TEXT NOT NULL,  -- Hinweis, was in der Datei fehlt
  current INTEGER NOT NULL,  -- 1 = Stand für die Working Version
  who TEXT NOT NULL,  -- Konto, das die Datei hochgeladen hat
  at TEXT NOT NULL,  -- Zeitpunkt des Hochladens
  PRIMARY KEY (project, id)
);
CREATE TABLE IF NOT EXISTS covers (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  settings TEXT NOT NULL,  -- Angaben auf dem Deckblatt (JSON)
  who TEXT NOT NULL,  -- Konto, das zuletzt geändert hat
  at TEXT NOT NULL,  -- Zeitpunkt der letzten Änderung
  rev INTEGER NOT NULL,  -- Stand, zählt bei jeder Änderung hoch
  PRIMARY KEY (project, book)
);
CREATE TABLE IF NOT EXISTS images (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  id TEXT NOT NULL,  -- Kennung aus dem Inhalt, gleiche Bilder liegen nur einmal vor
  type TEXT NOT NULL,  -- Dateityp wie image/png
  data BLOB NOT NULL,  -- das Bild selbst
  released INTEGER NOT NULL DEFAULT 0,  -- 1 = steht in einem Release und bleibt erhalten
  PRIMARY KEY (project, book, id)
);
CREATE TABLE IF NOT EXISTS comments (
  id TEXT PRIMARY KEY,  -- Kennung des Kommentars
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  topic TEXT NOT NULL,  -- Abschnitt, zu dem der Kommentar gehört
  parent TEXT REFERENCES comments(id) ON DELETE CASCADE,  -- Kommentar, auf den geantwortet wird
  text TEXT NOT NULL,  -- Text des Kommentars
  who TEXT NOT NULL,  -- Konto, das ihn geschrieben hat
  at TEXT NOT NULL,  -- Zeitpunkt, zu dem er geschrieben wurde
  done INTEGER NOT NULL DEFAULT 0,  -- 1 = erledigt
  anchor TEXT  -- markierte Textstelle mit dem Text davor und danach (JSON)
);
CREATE TABLE IF NOT EXISTS releases (
  id TEXT PRIMARY KEY,  -- Kennung des Release
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  n INTEGER NOT NULL,  -- laufende Nummer im Buch
  at TEXT NOT NULL,  -- Zeitpunkt des Release
  note TEXT NOT NULL,  -- Notiz zum Release
  who TEXT NOT NULL,  -- Konto, das es erstellt hat
  content TEXT NOT NULL,  -- eingefrorener Inhalt des Buchs (JSON)
  look TEXT NOT NULL,  -- Aussehen beim Einfrieren mit Bildern und Farben (JSON)
  changes TEXT NOT NULL,  -- Änderungen seit dem vorigen Release (JSON)
  UNIQUE (project, book, n)
);
-- Schreibhilfe: Vektoren der Absätze (hash = Text ohne Auszeichnung) und was ein Konto ausgeblendet hat
CREATE TABLE IF NOT EXISTS vectors (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  model TEXT NOT NULL,  -- Embedding-Modell, mit dem gerechnet wurde
  hash TEXT NOT NULL,  -- Prüfsumme des Absatzes
  data BLOB NOT NULL,  -- Vektor des Absatzes
  PRIMARY KEY (project, model, hash)
);
-- Prüfung vor dem Release: ähnliche Absätze je Buch für einen Stand, dazu Urteil der KI und Begründung je Punkt (key = genau dieser Wortlaut)
CREATE TABLE IF NOT EXISTS checks (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  stand TEXT NOT NULL,  -- Prüfsumme des geprüften Buchinhalts
  model TEXT NOT NULL,  -- Modell, mit dem verglichen wurde
  pairs TEXT NOT NULL,  -- gefundene ähnliche Absätze (JSON)
  PRIMARY KEY (project, book)
);
CREATE TABLE IF NOT EXISTS check_notes (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  key TEXT NOT NULL,  -- Prüfsumme des Punkts mit genau diesem Wortlaut
  verdict TEXT NOT NULL DEFAULT 'null',  -- Urteil der KI (JSON)
  reason TEXT NOT NULL DEFAULT '',  -- Begründung, warum der Punkt so bleibt
  who TEXT NOT NULL DEFAULT '',  -- Konto, das ihn begründet hat
  at TEXT NOT NULL DEFAULT '',  -- Zeitpunkt der Begründung
  PRIMARY KEY (project, book, key)
);
-- Initial befüllen: ein Auftrag je Abschnitt. sources: Abschnitte der vollständigen Dokumentation, aus denen der Text stammt. checked: wann ihn jemand geprüft hat
CREATE TABLE IF NOT EXISTS fills (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  topic TEXT NOT NULL,  -- Abschnitt, den die KI schreibt
  status TEXT NOT NULL,  -- Stand des Auftrags, z. B. waiting, done oder nothing
  note TEXT NOT NULL DEFAULT '',  -- Hinweis der KI oder Fehlermeldung
  sources TEXT NOT NULL DEFAULT '[]',  -- Abschnitte, aus denen der Text stammt (JSON)
  checked TEXT,  -- Zeitpunkt, zu dem ihn jemand geprüft hat
  who TEXT NOT NULL,  -- Konto, das den Auftrag gegeben hat
  at TEXT NOT NULL,  -- Zeitpunkt des Auftrags
  PRIMARY KEY (project, topic)
);
-- Aufgaben, siehe tasks.py. marks: bis zu welchem Stand (base) die Änderungen eines Abschnitts erledigt und bis zu welchem (seen) sie verglichen sind
CREATE TABLE IF NOT EXISTS marks (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  topic TEXT NOT NULL,  -- Kennung des Abschnitts
  base TEXT NOT NULL,  -- Fassung, bis zu der alle Änderungen erledigt sind (JSON)
  since TEXT NOT NULL,  -- Zeitpunkt, seit dem base gilt
  seen TEXT NOT NULL,  -- Fassung, bis zu der verglichen wurde (JSON)
  at TEXT NOT NULL,  -- Änderungszeitpunkt des Abschnitts beim letzten Vergleich
  PRIMARY KEY (project, topic)
);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,  -- Kennung der Aufgabe
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  source TEXT NOT NULL,  -- geänderter Abschnitt der vollständigen Dokumentation
  book TEXT NOT NULL,  -- Buch, das angepasst werden soll
  topic TEXT NOT NULL,  -- betroffener Abschnitt in diesem Buch
  changes TEXT NOT NULL,  -- was sich geändert hat, je Paar vorher und nachher (JSON)
  spot TEXT NOT NULL,  -- betroffene Stelle mit Vorschlag der KI (JSON)
  note TEXT NOT NULL,  -- Hinweis zur Aufgabe
  status TEXT NOT NULL DEFAULT 'open',  -- open, done oder ignored
  reason TEXT NOT NULL DEFAULT '',  -- Begründung, warum es das Buch nicht betrifft
  who TEXT,  -- Konto, das die Aufgabe erledigt hat
  made TEXT NOT NULL,  -- Zeitpunkt, zu dem die Aufgabe entstand
  at TEXT  -- Zeitpunkt, zu dem sie erledigt wurde
);
-- Übersetzungen, siehe translate.py. key: Wortlaut des Originals. status: machine, checked, failed. old: Übersetzung des vorigen Wortlauts
CREATE TABLE IF NOT EXISTS book_languages (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  lang TEXT NOT NULL,  -- Kürzel der Sprache
  paused INTEGER NOT NULL DEFAULT 0,  -- 1 = Übersetzung angehalten
  urgent INTEGER NOT NULL DEFAULT 1,  -- 1 = sofort übersetzen, 0 = warten, bis niemand mehr schreibt
  problem TEXT NOT NULL DEFAULT '',  -- Fehlermeldung, warum es nicht weitergeht
  who TEXT NOT NULL,  -- Konto, das die Übersetzung gestartet hat
  at TEXT NOT NULL,  -- Zeitpunkt des Starts
  PRIMARY KEY (project, book, lang)
);
CREATE TABLE IF NOT EXISTS translations (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  lang TEXT NOT NULL,  -- Kürzel der Sprache
  key TEXT NOT NULL,  -- Kennung aus dem Wortlaut des Originals
  source TEXT NOT NULL,  -- Wortlaut des Originals
  text TEXT NOT NULL,  -- Übersetzung
  status TEXT NOT NULL,  -- machine = von der KI, checked = geprüft, failed = misslungen
  note TEXT NOT NULL DEFAULT '',  -- Hinweis, z. B. warum es misslang
  old TEXT NOT NULL DEFAULT 'null',  -- voriges Original mit seiner Übersetzung (JSON)
  who TEXT NOT NULL,  -- Konto, das zuletzt geändert hat
  at TEXT NOT NULL,  -- Zeitpunkt der letzten Änderung
  PRIMARY KEY (project, book, lang, key)
);
-- Deutsch und Englisch gleichwertig, siehe both_ways.py. rewrites: Änderungen am Englischen, die noch ins Original gehören
CREATE TABLE IF NOT EXISTS rewrites (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  lang TEXT NOT NULL,  -- Sprache, in der geändert wurde
  key TEXT NOT NULL,  -- Kennung aus dem Wortlaut des Originals
  source TEXT NOT NULL,  -- Wortlaut des Originals, der sich ändern soll
  text TEXT NOT NULL,  -- neuer Wortlaut in der anderen Sprache
  before TEXT NOT NULL,  -- Übersetzung vor der Änderung (JSON)
  status TEXT NOT NULL DEFAULT 'waiting',  -- waiting = steht aus, failed = die KI konnte es nicht
  who TEXT NOT NULL,  -- Konto, das geändert hat
  at TEXT NOT NULL,  -- Zeitpunkt der Änderung
  PRIMARY KEY (project, book, lang, key)
);
-- Herkunft jeder Übersetzung in einem Buch, in beide Richtungen
CREATE TABLE IF NOT EXISTS translation_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,  -- laufende Nummer
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  book TEXT NOT NULL,  -- Kennung des Buchs
  topic TEXT NOT NULL,  -- Abschnitt, in dem der Text steht
  source TEXT NOT NULL,  -- Sprache, aus der übersetzt wurde
  target TEXT NOT NULL,  -- Sprache, in die übersetzt wurde
  original TEXT NOT NULL,  -- Wortlaut, der übersetzt wurde
  text TEXT NOT NULL,  -- Übersetzung
  model TEXT NOT NULL,  -- Modell, leer = von Hand übersetzt
  prompt TEXT NOT NULL,  -- Fassung der Anweisung an das Modell
  who TEXT NOT NULL,  -- Konto, das den Ausgangstext oder die Übersetzung geschrieben hat
  at TEXT NOT NULL  -- Zeitpunkt der Übersetzung
);
CREATE INDEX IF NOT EXISTS translation_log_topic ON translation_log (project, book, topic);
-- Kommentare in der anderen Sprache. Der Kommentar selbst bleibt, wie er geschrieben wurde
CREATE TABLE IF NOT EXISTS comment_languages (
  comment TEXT PRIMARY KEY REFERENCES comments(id) ON DELETE CASCADE,  -- Kommentar
  lang TEXT NOT NULL,  -- Sprache, in der er geschrieben wurde
  status TEXT NOT NULL,  -- waiting = steht aus, done = übersetzt, same = in beiden Sprachen gleich, failed = misslungen
  text TEXT NOT NULL DEFAULT '',  -- Übersetzung
  model TEXT NOT NULL DEFAULT '',  -- Modell, das übersetzt hat
  prompt TEXT NOT NULL DEFAULT '',  -- Fassung der Anweisung an das Modell
  at TEXT NOT NULL DEFAULT ''  -- Zeitpunkt der Übersetzung
);
CREATE TABLE IF NOT EXISTS hidden_hints (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  account TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,  -- Konto, das den Hinweis ausgeblendet hat
  topic TEXT NOT NULL,  -- Abschnitt, in dem der Hinweis steht
  key TEXT NOT NULL,  -- Kennung des Hinweises
  PRIMARY KEY (project, account, topic, key)
);
-- Wortliste: welches Wort gilt und welche dafür nicht (eins je Zeile). Mit Kurzform steht es im Abkürzungsverzeichnis, note erklärt es
CREATE TABLE IF NOT EXISTS terms (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  id TEXT NOT NULL,  -- Kennung des Eintrags
  word TEXT NOT NULL,  -- Wort, das gilt
  avoid TEXT NOT NULL,  -- Wörter, die man dafür nicht schreiben soll, eins je Zeile
  short TEXT NOT NULL DEFAULT '',  -- Kurzform fürs Abkürzungsverzeichnis
  note TEXT NOT NULL DEFAULT '',  -- Erklärung des Worts
  PRIMARY KEY (project, id)
);
-- Einstellungen, die Administratoren in der App ändern, siehe rag.py
CREATE TABLE IF NOT EXISTS app_settings (
  name TEXT PRIMARY KEY,  -- Name der Einstellung, z. B. rag
  value TEXT NOT NULL  -- Wert der Einstellung (JSON)
);
-- Vektoren der Stellen für „Buch fragen“
CREATE TABLE IF NOT EXISTS chunk_vectors (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  model TEXT NOT NULL,  -- Embedding-Modell, mit dem gerechnet wurde
  hash TEXT NOT NULL,  -- Prüfsumme der Stelle
  data BLOB NOT NULL,  -- Vektor der Stelle
  PRIMARY KEY (project, model, hash)
);
-- Verbindung zu GitLab oder GitHub. token verlässt den Server nie, siehe repos.py
CREATE TABLE IF NOT EXISTS repos (
  project TEXT PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  kind TEXT NOT NULL,  -- gitlab oder github
  url TEXT NOT NULL,  -- Adresse des Repositorys
  branch TEXT NOT NULL,  -- Branch, der gelesen wird
  token TEXT NOT NULL,  -- Zugangsschlüssel zum Repository
  sha TEXT NOT NULL DEFAULT '',  -- zuletzt eingelesener Commit
  at TEXT  -- Zeitpunkt des letzten Einlesens
);
-- Zuletzt gelesener Code (nur Textdateien ohne Zugangsdaten, gepackt), damit der nächste Stand damit verglichen werden kann
CREATE TABLE IF NOT EXISTS sources (
  project TEXT PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  files BLOB NOT NULL  -- die Textdateien, gepackt
);
-- Delta-Sheets: ein Blatt je eingelesenem Stand, eine Zeile je Änderung. final hält beim Abschließen alles fest, wie es dann dasteht
CREATE TABLE IF NOT EXISTS sheets (
  id TEXT PRIMARY KEY,  -- Kennung des Blatts
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  n INTEGER NOT NULL,  -- laufende Nummer im Projekt
  source TEXT NOT NULL,  -- woher der Stand kommt, z. B. gitlab, github oder document
  name TEXT NOT NULL,  -- Name des Repositorys oder der Datei
  before TEXT NOT NULL,  -- voriger Stand
  after TEXT NOT NULL,  -- neuer Stand
  commits TEXT NOT NULL,  -- Commits dazwischen (JSON)
  notes TEXT NOT NULL,  -- Hinweise zum Blatt (JSON)
  first INTEGER NOT NULL,  -- 1 = erstes Blatt, ohne Stand zum Vergleichen
  skipped INTEGER NOT NULL,  -- Zahl der Dateien, die nicht gelesen wurden
  who TEXT NOT NULL,  -- Konto, das den Stand eingelesen hat
  at TEXT NOT NULL,  -- Zeitpunkt des Einlesens
  closer TEXT,  -- Konto, das das Blatt abgeschlossen hat
  closed TEXT,  -- Zeitpunkt des Abschlusses
  final TEXT,  -- Inhalt des Blatts beim Abschluss (JSON)
  UNIQUE (project, n)
);
CREATE TABLE IF NOT EXISTS sheet_rows (
  id TEXT PRIMARY KEY,  -- Kennung der Zeile
  sheet TEXT NOT NULL REFERENCES sheets(id) ON DELETE CASCADE,  -- Blatt, zu dem die Zeile gehört
  n INTEGER NOT NULL,  -- Nummer im Blatt
  key TEXT NOT NULL,  -- Kennung des Themas, gleich über mehrere Blätter
  kind TEXT NOT NULL,  -- worum es geht, z. B. setting, endpoint, table oder section
  change TEXT NOT NULL,  -- new, changed, gone oder stale (steht nur in der Dokumentation)
  title TEXT NOT NULL,  -- Überschrift der Zeile
  says TEXT NOT NULL,  -- Aussage, die jetzt gilt
  detail TEXT NOT NULL,  -- Unterschied im Code
  path TEXT NOT NULL,  -- Datei im Code
  line INTEGER NOT NULL,  -- Zeile in der Datei
  needs TEXT NOT NULL,  -- Wörter, die in der Dokumentation stehen müssen (JSON)
  topic TEXT NOT NULL,  -- vorgeschlagener Abschnitt
  slot TEXT,  -- vorgeschlagene Tabellenzeile (JSON)
  suggestion TEXT NOT NULL,  -- vorgeschlagener Text
  spots TEXT NOT NULL,  -- betroffene Stellen der Dokumentation (JSON)
  search TEXT NOT NULL,  -- Suche nach betroffenen Stellen: waiting, done oder failed
  note TEXT NOT NULL DEFAULT '',  -- Hinweis zur Suche
  data TEXT NOT NULL DEFAULT '',  -- Inhalt des Abschnitts aus einer eingelesenen Datei (JSON)
  status TEXT NOT NULL DEFAULT 'open',  -- open, taken, ignored oder later
  written TEXT NOT NULL DEFAULT '',  -- Wortlaut, der übernommen wurde
  reason TEXT NOT NULL DEFAULT '',  -- Begründung der Entscheidung
  who TEXT,  -- Konto, das entschieden hat
  at TEXT  -- Zeitpunkt der Entscheidung
);
CREATE TRIGGER IF NOT EXISTS sheets_frozen BEFORE UPDATE ON sheets WHEN OLD.closed IS NOT NULL BEGIN SELECT RAISE(ABORT, 'Abgeschlossene Blätter sind unveränderlich'); END;
CREATE TRIGGER IF NOT EXISTS sheet_rows_frozen BEFORE UPDATE ON sheet_rows WHEN (SELECT closed FROM sheets WHERE id = OLD.sheet) IS NOT NULL
  BEGIN SELECT RAISE(ABORT, 'Abgeschlossene Blätter sind unveränderlich'); END;
-- Begriffsmodell: Arten (kind), Beziehungsarten (verb), Begriffe (concept) und Beziehungen (link), data nach concepts.MODELS.
-- confirmed = 0: Vorschlag, den noch niemand bestätigt hat. who ist leer, solange der Eintrag so ist, wie er eingelesen wurde
CREATE TABLE IF NOT EXISTS concepts (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  sort TEXT NOT NULL,  -- kind, verb, concept oder link
  id TEXT NOT NULL,  -- Kennung des Eintrags
  data TEXT NOT NULL,  -- Inhalt des Eintrags (JSON)
  confirmed INTEGER NOT NULL DEFAULT 0,  -- 0 = Vorschlag, 1 = bestätigt
  who TEXT,  -- Konto, das zuletzt geändert hat
  at TEXT NOT NULL,  -- Zeitpunkt der letzten Änderung
  rev INTEGER NOT NULL DEFAULT 1,  -- Stand, zählt bei jeder Änderung hoch
  PRIMARY KEY (project, sort, id)
);
-- Was ein Buch anders macht: Begriff ausblenden, dazunehmen (show) oder anders erklären (notes, je Sprache)
CREATE TABLE IF NOT EXISTS concept_books (
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  concept TEXT NOT NULL,  -- Kennung des Begriffs
  book TEXT NOT NULL,  -- Kennung des Buchs
  show INTEGER,  -- 1 = im Buch zeigen, 0 = ausblenden, NULL = wie von selbst
  notes TEXT NOT NULL DEFAULT '{}',  -- eigene Erklärung für dieses Buch, je Sprache (JSON)
  PRIMARY KEY (project, concept, book)
);
-- Neue Begriffe, nach denen docsi im Eingang fragt. noise: von der KI ausgesiebt, judged: von ihr geprüft
CREATE TABLE IF NOT EXISTS term_hints (
  id TEXT PRIMARY KEY,  -- Kennung des Hinweises
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  key TEXT NOT NULL,  -- Grundform des Worts
  word TEXT NOT NULL,  -- Wort, wie es im Text steht
  book TEXT NOT NULL,  -- Buch, in dem es steht
  status TEXT NOT NULL DEFAULT 'open',  -- open, noise, taken oder ignored
  judged INTEGER NOT NULL,  -- 1 = von der KI geprüft
  data TEXT NOT NULL,  -- Beispielsatz und Vorschlag der KI (JSON)
  who TEXT,  -- Konto, das entschieden hat
  at TEXT NOT NULL,  -- Zeitpunkt des Hinweises oder der Entscheidung
  UNIQUE (project, key)
);
-- Eingang: Ergebnisse aus Besprechungen, geschickt von bloodhound. Der Schlüssel dazu liegt nur als Hash hier
CREATE TABLE IF NOT EXISTS inbox_keys (
  id TEXT PRIMARY KEY,  -- Kennung des Schlüssels
  name TEXT NOT NULL,  -- Name, an dem er zu erkennen ist
  hash TEXT NOT NULL UNIQUE,  -- Hash des Schlüssels
  at TEXT NOT NULL  -- Zeitpunkt, zu dem er angelegt wurde
);
CREATE TABLE IF NOT EXISTS inbox_senders (
  key TEXT NOT NULL REFERENCES inbox_keys(id) ON DELETE CASCADE,  -- Schlüssel, der einliefern darf
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, in das er einliefern darf
  PRIMARY KEY (key, project)
);
CREATE TABLE IF NOT EXISTS inbox (
  id TEXT PRIMARY KEY,  -- Kennung des Ergebnisses
  project TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,  -- Projekt, zu dem der Eintrag gehört
  source TEXT NOT NULL,  -- Name des Protokolls in bloodhound
  ext TEXT NOT NULL,  -- Kennung des Ergebnisses in bloodhound
  term TEXT NOT NULL,  -- Art des Ergebnisses, siehe inbox.KINDS
  text TEXT NOT NULL,  -- Aussage des Ergebnisses
  quote TEXT NOT NULL,  -- Stelle im Protokoll, aus der es stammt
  topic TEXT NOT NULL,  -- Thema in bloodhound
  date TEXT NOT NULL,  -- Datum der Aussage
  meeting TEXT NOT NULL,  -- Titel der Besprechung
  warning TEXT NOT NULL,  -- Warnung von bloodhound, z. B. zu einem Widerspruch
  status TEXT NOT NULL DEFAULT 'open',  -- open, done oder rejected
  search TEXT NOT NULL DEFAULT 'waiting',  -- Suche nach betroffenen Stellen: waiting, judged, words oder failed
  note TEXT NOT NULL DEFAULT '',  -- Hinweis zur Suche
  news TEXT,  -- neue Fassung, die später kam (JSON)
  who TEXT,  -- Konto, das zuletzt entschieden hat
  at TEXT NOT NULL,  -- Zeitpunkt der letzten Änderung
  UNIQUE (project, source, ext)
);
-- Verweise von einer Stelle der Working Version auf ein Ergebnis. Eigene Tabelle, damit sie nie in ein Release kommen (siehe books.FROZEN)
CREATE TABLE IF NOT EXISTS inbox_spots (
  id TEXT PRIMARY KEY,  -- Kennung des Verweises
  entry TEXT NOT NULL REFERENCES inbox(id) ON DELETE CASCADE,  -- Ergebnis im Eingang
  book TEXT NOT NULL,  -- Kennung des Buchs
  topic TEXT NOT NULL,  -- Abschnitt, in dem die Stelle steht
  kind TEXT NOT NULL,  -- Art der Stelle: text, table oder code
  text TEXT NOT NULL,  -- Wortlaut der Stelle
  verdict TEXT NOT NULL,  -- Verhältnis zum Ergebnis, z. B. conflict, related oder known
  sure INTEGER NOT NULL,  -- 1 = die KI ist sich sicher
  reason TEXT NOT NULL,  -- Begründung der KI
  suggestion TEXT NOT NULL,  -- vorgeschlagener neuer Wortlaut
  old TEXT NOT NULL,  -- Angabe, die nicht mehr stimmt
  new TEXT NOT NULL,  -- Angabe, die jetzt gilt
  status TEXT NOT NULL DEFAULT 'found',  -- found, confirmed oder dropped
  who TEXT,  -- Konto, das zuletzt entschieden hat
  at TEXT NOT NULL  -- Zeitpunkt der letzten Änderung
);
-- Releases sind eingefroren: Die Datenbank selbst lehnt Änderungen ab
CREATE TRIGGER IF NOT EXISTS releases_frozen BEFORE UPDATE ON releases BEGIN SELECT RAISE(ABORT, 'Releases sind unveränderlich'); END;
"""

# Spalten, die nach der ersten Version dazukamen: CREATE TABLE IF NOT EXISTS ergänzt sie in einer vorhandenen Datenbank nicht
ADDED = (("terms", "short", "TEXT NOT NULL DEFAULT ''"), ("terms", "note", "TEXT NOT NULL DEFAULT ''"),
         ("sheet_rows", "data", "TEXT NOT NULL DEFAULT ''"), ("projects", "removed", "TEXT"), ("projects", "remover", "TEXT"),
         ("releases", "points", "TEXT NOT NULL DEFAULT '[]'"),        # offene Punkte der Prüfung mit Begründung (JSON)
         ("releases", "translations", "TEXT NOT NULL DEFAULT '{}'"),  # eingefrorene Übersetzungen je Sprache (JSON)
         ("audiences", "form", "TEXT NOT NULL DEFAULT ''"))           # Gliederung: nach der Norm, One-Pager oder Produktblatt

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

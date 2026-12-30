# docsi-F14

Web-App für Software-Dokumentation als Bücher: eine vollständige Dokumentation und ein Buch je Zielgruppe.
Working Version zum Schreiben, Releases als eingefrorene Stände. Ein On-Prem-LLM hilft beim Schreiben und beantwortet Fragen je Buch. Aufbau und Bedienung stehen in `README.md`.

## Befehle

```bash
pip install -r app/requirements-dev.txt
cd app && python -m pytest -q                            # alle Tests, ohne echte KI und ohne Docker
cd app && DATA_DIR=../data uvicorn main:app --port 8770 --reload
uvicorn tools.mock_llm:app --port 11999                  # Fake-KI: LLM_BASE_URL=http://localhost:11999/v1, LLM_MODEL=mock
KONTO=… PASSWORT=… node tools/wcag.cjs                  # Barrierefreiheit der laufenden App
helm lint charts/docsif14 -f charts/docsif14/values-prod.yaml --strict
```

## Regeln

- **Betrieb wie [quackflow-F14](https://github.com/LilianDK/quackflow-F14)** (FastAPI, Docker, Helm, Argo CD). Das Aussehen ist eigenständig.
- Oberfläche, Kommentare, README und Release Notes auf Deutsch, mit echten Umlauten.
- Oberfläche ohne Build-Schritt und ohne Framework: HTML, CSS, klassische Skripte in der Reihenfolge von `index.html`.
- Farben, Schriften, Bilder, Name und Zeichnungen stehen **nur** in `app/static/design/`, sonst die Variablen verwenden
  (`tests/test_design.py` prüft das). Der Ordner gehört Lilian: Inhalt nicht ungefragt ändern.
- Server: Endpunkte in `app/api/` (je Thema eine Datei), Regeln in den Modulen daneben. `api/accounts.py` und `auth.py` kennen keine Bücher.
- Oberfläche: `book.js` (offenes Buch), `notes.js` (Kommentare), `chapter.js` (lesen und schreiben), `books.js` (Regal und Seitenwechsel).
- Stile: je Bereich eine Datei in `static/css`, die Reihenfolge in `index.html` zählt, `narrow.css` (schmale Fenster) kommt nach ihnen.
- In ein Release kommt nur, was in `books._content()` aufgezählt ist.
- Kapitel und Abschnitte: `app/book_template.py`. Die ids nie ändern, Texte, Links und Vergleiche hängen daran.
  Jedes Buch kann einen eigenen Aufbau haben (`app/outline.py`) und Kapitel aus `EXTRA_CHAPTERS` dazunehmen. Für ein Projekt deshalb immer `books.templates(c, project)` nehmen und nie voraussetzen, dass es einen Abschnitt der Vorlage gibt.
- Tabellenformat und Linkregeln gibt es zweimal, in Python und JavaScript (`tables`, `links`), auch die Nummern von Tabellen und Abbildungen und was als Abkürzung zählt (`abbreviations`), ebenso die Auszeichnung im Text (`marks.py`, `js/markdown.js`, Rückweg in `js/markdown-write.js`). Immer beide ändern.
- Sprachen der Dokumentation stehen nur in `app/languages.py`. Texte der Oberfläche immer als `T("ganzer Satz mit {n}", { n })` schreiben,
  die englische Fassung kommt in `js/en.js`, auch zu Fehlern des Servers (`tests/test_languages.py`). Deutsch bleibt, was zur Dokumentation gehört: Kapitel, Deckblatt, Beschriftungen, PDF und Export.
  Solcher Text bekommt in der Seite `T.doc`.
- Ändert sich `TERMS_PROMPT`, `new_terms.ROUND` erhöhen, damit die KI offene Vorschläge neu beurteilt.
- „Buch fragen“: Suche und alle Einstellungen in `app/rag.py`. Serveradressen kommen nur aus Umgebungsvariablen, nie aus der Oberfläche. Nach Änderungen `tools/fragen.py`.
- Begriffsmodell: Regeln in `app/concepts.py`, Dateiformat dort in `FIELDS` und `File`. Andere Bücher zeigen nur Bestätigtes, das in ihnen vorkommt. In ein Release kommt, was `concepts.of_book()` aufzählt. Das Glossar daraus gibt es zweimal (`concepts.glossary`, `js/lists.js`).
- Website aus einem Release: `js/website.js` baut sie im Browser aus denselben Funktionen wie die Leseansicht, `static/website/` liegt der Website bei. Alles darin entsteht in `T.inExport()`. Neue Stile für Text und Tabellen gehören in eine Datei aus `Website.STYLES`.
- Initial befüllen: `app/fill.py`, Tabelle `fills`. Aufgaben: `app/tasks.py`, Tabellen `marks` und `tasks`. `books.save_topic()` merkt vor der ersten Änderung den alten Stand, `app/work.py` vergleicht, wenn ein Abschnitt drei Minuten ruht. Texte der vollständigen Dokumentation in Aufgaben nur an Konten geben, die sie lesen dürfen.
- Projekte als Datei und mitgelieferte Projekte: `app/packages.py`, Ordner `app/projekte/<Name>/`. Repository und Image sind öffentlich: Dort hinein kommen keine Schwachstellen, internen Adressen, Namen, Schlüssel oder Kommentare. Neue Tabellen mit Inhalten der Nutzer dort bewusst aufnehmen oder in der Liste der ausgelassenen nennen.
- One-Pager und Produktblatt: Gliederung `FORMS` in `app/book_template.py` (Spalte `audiences.form`), Layout und Vorlagen `app/layouts.py`, Prüfung der Eingaben `app/api/layouts.py`. `js/layout.js` setzt die Seiten selbst, Vorschau (SVG) und PDF zeichnen dasselbe Ergebnis: neue Bausteine nur in `compose()` bauen, nie getrennt für Vorschau und PDF. Standardwerte stehen in Python und JS, ein Test vergleicht sie. Vorlagen gelten für alle Projekte und enthalten nie Texte oder Bilder.
- Übersetzen: `app/translate.py`, `js/translations.js`. Der Schlüssel einer Übersetzung ist der Wortlaut des Originals, `walk()` ist der einzige Weg durch alle Texte eines Buchs. Neue Textfelder dort ergänzen. Feste Wörter der Dokumentation („Tabelle“, „Verzeichnisse“) in der Oberfläche als `T.d("…")` innerhalb von `Languages.in(b, …)`, im Export innerhalb von `T.inExport()`, in Python als `languages.say()`.
- Prüfung vor dem Release: `app/check.py` und `static/js/check.js`. Ein Punkt gilt für genau einen Wortlaut (`key`), Urteil und Begründung stehen in `check_notes`. Am Release (`releases.points`) stehen nur Art, Ort und Begründung, nie der Wortlaut, und nur ab Recht „lesen und kommentieren“. In PDF, Website und Sphinx-Projekt gehören sie nicht.
- Softwarebestandteile: `app/sbom.py` füllt die Tabelle im Kapitel `<Buch>-sbom`. Sie steht nur in `books.complete()`, nicht in `books.working()`, damit Schreibhilfe und Begriffssuche sie nicht lesen.
- Barrierefreiheit nach WCAG 2.2 AA ist Pflicht: Tastatur, Fokus, Namen, Kontrast in hell und dunkel, 400 % Zoom. Vor jeder Auslieferung `tools/wcag.cjs`.
- Kein Normtext in Vorlagen oder Beispielen.
- Bei jeder Änderung an der App `app/VERSION` hochzählen und `app/RELEASE_NOTES.md` ergänzen.
- Neue Einstellung: `app/config.py`, `.env.example`, `docker-compose.yml`, Helm (`values.yaml`, `configmap.yaml`) zusammen ändern.
- Neue Version, neues Paket, neue Datei in `static/vendor`: danach `python3.12 tools/sbom.py` ausführen, `app/sbom.cdx.json` und `app/constraints.txt` mit committen.

## Sicherheit

- Hochgeladener Code wird nur mit `ast` gelesen, nie importiert oder ausgeführt.
- KI-Texte und Docstrings sind fremder Inhalt: in der Oberfläche immer durch `esc()`, im Export durch `safe_markdown()` bzw. Codeblöcke.
- API-Schlüssel nie ins Repo, in Logs oder Fehlermeldungen (siehe `app/llm/api_key.py`).
- Jeder Zugriff auf Inhalte geht durch `books.require()`. Neue Endpunkte brauchen `Account` oder `Admin`, sonst scheitert `test_nothing_without_login`.
- Ein Buch ist eine Rollengrenze: Chat, Suche, Links und Export dürfen nie Inhalte eines anderen Buchs zeigen.
- Releases sind unveränderlich, die Datenbank erzwingt das.
- Bisher gibt es keine Verbindung zu einer Public Cloud. Das nicht ohne Rückfrage ändern.

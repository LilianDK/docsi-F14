# docsi-F14

Web app for software documentation as books: one complete documentation and one book per audience.
Working version for writing, releases as frozen states. An on-prem LLM helps with writing and answers questions per book. Structure and use are described in `README.md`.

## Commands

```bash
pip install -r app/requirements-dev.txt
cd app && python -m pytest -q                            # all tests, without a real AI and without Docker
cd app && DATA_DIR=../data uvicorn main:app --port 8770 --reload
uvicorn tools.mock_llm:app --port 11999                  # fake AI: LLM_BASE_URL=http://localhost:11999/v1, LLM_MODEL=mock
KONTO=… PASSWORT=… node tools/wcag.cjs                  # accessibility of the running app
helm lint charts/docsif14 -f charts/docsif14/values-prod.yaml --strict
```

## Rules

- **Operation like [quackflow-F14](https://github.com/LilianDK/quackflow-F14)** (FastAPI, Docker, Helm, Argo CD). The look is its own.
- Documentation on GitHub (README, this file, `docs/`) in English. Interface texts and comments in the code in German, with real umlauts. Release notes in both languages: `app/RELEASE_NOTES.md` and `app/RELEASE_NOTES.en.md`.
- Interface without a build step and without a framework: HTML, CSS, classic scripts in the order of `index.html`.
- Colours, fonts, images, name and drawings are **only** in `app/static/design/`, otherwise use the variables
  (`tests/test_design.py` checks this). The folder belongs to Lilian: do not change its content unasked.
- Server: endpoints in `app/api/` (one file per topic), rules in the modules next to it. `api/accounts.py` and `auth.py` know no books.
- Interface: `book.js` (open book), `notes.js` (comments), `chapter.js` (read and write), `books.js` (shelf and page changes).
- Styles: one file per area in `static/css`, the order in `index.html` counts, `narrow.css` (narrow windows) comes after them.
- Only what is listed in `books._content()` goes into a release.
- Chapters and sections: `app/book_template.py`. Never change the ids, because texts, links and comparisons depend on them.
  Every book can have its own structure (`app/outline.py`) and add chapters from `EXTRA_CHAPTERS`. For a project, therefore always use `books.templates(c, project)` and never assume that a section of the template exists.
- Table format and link rules exist twice, in Python and JavaScript (`tables`, `links`), as do the numbers of tables and figures and what counts as an abbreviation (`abbreviations`), and the markup in the text (`marks.py`, `js/markdown.js`, way back in `js/markdown-write.js`). Always change both.
- Languages of the documentation are only in `app/languages.py`. Always write interface texts as `T("ganzer Satz mit {n}", { n })`;
  the English version goes into `js/en.js`, also for errors of the server (`tests/test_languages.py`). What belongs to the documentation stays German: chapters, cover page, captions, PDF and export.
  Such text gets `T.doc` in the page.
- If `TERMS_PROMPT` changes, raise `new_terms.ROUND` so that the AI judges open suggestions again.
- “Buch fragen” (Ask this book): search and all settings in `app/rag.py`. Server addresses come only from environment variables, never from the interface. Run `tools/fragen.py` after changes.
- Concept model: rules in `app/concepts.py`, file format there in `FIELDS` and `File`. Other books only show confirmed concepts that appear in them. What `concepts.of_book()` lists goes into a release. The glossary made from it exists twice (`concepts.glossary`, `js/lists.js`).
- Website from a release: `js/website.js` builds it in the browser from the same functions as the reading view, `static/website/` is included in the website. Everything in it is created in `T.inExport()`. New styles for text and tables belong in a file from `Website.STYLES`.
- Initial fill: `app/fill.py`, table `fills`. Tasks: `app/tasks.py`, tables `marks` and `tasks`. `books.save_topic()` notes the old state before the first change, `app/work.py` compares once a section has rested for three minutes. Only give texts of the complete documentation in tasks to accounts that may read them.
- Projects as a file and projects supplied: `app/packages.py`, folder `app/projekte/<Name>/`. Repository and image are public: no vulnerabilities, internal addresses, names, keys or comments go in there. Add new tables with user content there deliberately, or name them in the list of those left out.
- One-pager and product sheet: outline `FORMS` in `app/book_template.py` (column `audiences.form`), layout and templates `app/layouts.py`, validation of the input `app/api/layouts.py`. `js/layout.js` sets the pages itself, and preview (SVG) and PDF draw the same result: build new blocks only in `compose()`, never separately for preview and PDF. Default values are in Python and JS, a test compares them. Templates apply to all projects and never contain texts or images.
- Translation: `app/translate.py`, `js/translations.js`. The key of a translation is the wording of the original, `walk()` is the only way through all texts of a book. Add new text fields there. Fixed words of the documentation („Tabelle“, „Verzeichnisse“) in the interface as `T.d("…")` within `Languages.in(b, …)`, in the export within `T.inExport()`, in Python as `languages.say()`.
- Both languages have equal rank: `app/both_ways.py` takes changes of the English text back into the original (table `rewrites`, always through `books.save_topic()`), translates comments (`comment_languages`) and records the lineage of every translation (`note()`, table `translation_log`). A translation must never start another one: after a way back, the English text is stored as checked under the key of the new German wording. No texts or names in the server log.
- Check before a release: `app/check.py` and `static/js/check.js`. A point applies to exactly one wording (`key`), verdict and reason are in `check_notes`. The release (`releases.points`) only holds kind, place and reason, never the wording, and only from the right “read and comment” upwards. They do not belong in PDF, website and Sphinx project.
- Software components: `app/sbom.py` fills the table in the chapter `<Buch>-sbom`. It is only in `books.complete()`, not in `books.working()`, so that writing aid and term search do not read it.
- Accessibility according to WCAG 2.2 AA is mandatory: keyboard, focus, names, contrast in light and dark, 400 % zoom. Run `tools/wcag.cjs` before every delivery.
- No text from standards in templates or examples.
- For every change to the app, raise `app/VERSION` and add to both release notes files (a test compares their versions).
- New setting: change `app/config.py`, `.env.example`, `docker-compose.yml`, Helm (`values.yaml`, `configmap.yaml`) together.
- New version, new package, new file in `static/vendor`: then run `python3.12 tools/sbom.py` and commit `app/sbom.cdx.json` and `app/constraints.txt` as well.

## Security

- Uploaded code is only read with `ast`, never imported or executed.
- AI texts and docstrings are foreign content: in the interface always through `esc()`, in the export through `safe_markdown()` or code blocks.
- Never put API keys into the repo, logs or error messages (see `app/llm/api_key.py`).
- Every access to content goes through `books.require()`. New endpoints need `Account` or `Admin`, otherwise `test_nothing_without_login` fails.
- A book is a role boundary: chat, search, links and export must never show content of another book.
- Releases cannot be changed, the database enforces this.
- So far there is no connection to a public cloud. Do not change that without asking.

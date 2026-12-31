# docsi-F14

Software documentation as books, with an on-prem LLM.

The books are on the left: one complete documentation and a separate book for each audience. People write together in the
working version and pass on releases.

```
Browser ──► app (FastAPI, :8770) ──► SQLite in the folder data   accounts, texts, comments, releases, images
                     ├─────────────► on-prem LLM                 draft a section, questions about a book
                     └─────────────► export                      PDF in the browser, Sphinx project (ZIP) for HTML and EPUB
```

## Start

```bash
docker login dhi.io          # once, with your Docker Hub account (free)
cp .env.example .env        # optional: preset LLM_BASE_URL and LLM_MODEL
docker compose up -d --build
docker compose logs app     # shows the setup code at the first start
```

Then open http://localhost:8770/#einrichten-CODE and create the first account. It manages projects, audiences and access.

The image builds on [Docker Hardened Images](https://docs.docker.com/dhi/). It contains no shell and no apt and runs as the user
`nonroot` (65532) with a read-only file system. On Linux, the folder `data` must belong to this user
(`sudo chown -R 65532:65532 data`), or you set `APP_USER` in `.env` to your own id, for example `1000:1000`.
`bash tools/image_pruefen.sh <image>` checks a finished image; in the workflow on GitHub this happens before every upload.

At the first start, docsi creates the projects from [`app/projekte`](app/projekte), each exactly once. Existing projects stay unchanged.
The documentation supplied is a public version without information on security and internal operation.

To try it out on your own computer, it also works without Docker and without a sign-in (Python 3.12 or later):

```bash
cd app && pip install -r requirements.txt
LOCAL_ACCOUNT="My name" DATA_DIR=../data uvicorn main:app --host 127.0.0.1 --port 8770
```

`LOCAL_ACCOUNT` switches the sign-in off. The app then only starts on 127.0.0.1 and only answers through localhost.
`OPEN_ACCESS=true` also switches it off in the network. Anyone who can reach the address may then read, change and delete everything.

Afterwards, `python tools/beispiel.py http://localhost:8770` creates sample documentation about the app itself as its own project.

## Changing the look

Colours, fonts, images, name, logo, animals and dachshund are in [`app/static/design`](app/static/design/ANLEITUNG.md) (guide in German).
Change a file, save it, reload the page. With Docker Compose no new build is needed.

## Use

1. **Create a project**, with code if you like (ZIP or `.py` files). The code is only read, never executed.
   A deleted project stays in the trash on the Projects page for 30 days, after that it is gone for good.
2. **Describe audiences**: who the documentation is for. Each audience gets its own book.
3. **Grant access**: per account and book, either only read releases, comment or edit.
4. **Initial fill**: The AI writes the empty sections of a book once from the complete documentation, as a draft with sources.
   If the complete documentation changes later, the inbox holds tasks for the other books.
5. **Write**: yourself or with a suggestion of the AI, with tables, links and comments on passages.
6. **Translate**: The AI transfers a book into English. A switch changes the language at the same place. Changes to the English text go back into the German original, see “Languages”.
7. **One-pager and product sheet**: Audiences can have their own short outline. The layout editor determines how the pages look in the PDF.
8. **Create a release**: first checks the whole book for duplicates, contradictions, broken links and open points, then shows the comparison with the last release and freezes the book with a cover page and a list of changes. Pass it on as a PDF or Sphinx project.

## Structure of a book

Anyone who may edit a book changes its structure on the page **Structure** on the left in the book: add, rename, move and take out chapters and sections.
Drag the handle with the mouse, or use the arrow keys on the handle with the keyboard. What has been taken out keeps its text and comments and is listed at the bottom under “Not in the book”.
Further chapters from templates such as “Konzepte” (concepts), “Produktangaben” (product information) and “Softwarebestandteile (SBOM)” (software components) can be added there (`EXTRA_CHAPTERS`).
The template from `app/book_template.py` is only the beginning, nothing is prescribed.

## Software components (SBOM)

In the chapter “Softwarebestandteile (SBOM)”, a bill of materials can be read in from a file: CycloneDX or SPDX as JSON, alternatively `package-lock.json`, `composer.lock`, `uv.lock`,
`poetry.lock`, `Cargo.lock` or `requirements.txt`. Lock files do not contain all the information; the app then says so above the table. The list applies to all books of the project with this chapter.

## Website from a release

Under **Releases**, **Website** downloads a release as a ZIP. After unpacking, `index.html` opens the book in the browser, without a server and without internet. The ZIP can also be placed on a
web server. It is created in the browser (`app/static/js/website.js`), and `app/static/website/` shapes the pages.

## Languages

The interface is available in German and English. The choice is under **Mehr** (**More**) and on the sign-in page, and each browser remembers it. The documentation itself does not
change with it: books have their own language switch as soon as they are translated (see “Use”). The release notes in the app follow the interface.

German is the language in the code. The English texts are in `app/static/js/en.js`, also for the messages of the server. `app/tests/test_languages.py` fails if a text has no English version.

### Translation in both directions

German and English have equal rank in books and comments. A translation never starts another one. Only the AI server that is connected anyway (`LLM_BASE_URL`) translates.

- **German to English:** as soon as a book is translated, every changed German paragraph gets a new English version once its section has rested for three minutes. The previous version stays visible until someone confirms the new one.
- **English to German:** on the page **Translate**, change an English text and choose **Save, also in German**. The AI transfers the change and replaces the German paragraph, table cell or own heading everywhere in this book, as a normal
  change by the person who saved. **Save only the English text** corrects the wording without touching the original. Headings from the template, cover page and abbreviations can only be changed at their source. Releases never change.
- **Comments:** the text stays as it was written. In the other interface language the translation is shown, with the original below it. The language of the interface while writing counts as the language of the comment. Comments from versions
  before 0.29.0 count as German, and the open ones are caught up on. Comments of fewer than three words are the same in both languages.
- **Not translated:** code, commands, link targets, uploaded files, names of projects and people, the word list, the concept model (it has its own fields for both languages), release notes and reasons, and the chat “Ask this book”, because a
  delay there would disturb the conversation.
- **Without AI:** everything is saved, marked as pending and caught up on as soon as the server answers.
- **Check:** if code, a link, a number or a negation is missing in the German answer, or if its structure has changed, the original stays as it is and the page says so.
- **Lineage:** the table `translation_log` records source text, translation, direction, time, model, prompt version and person of every translation in a book, including those by hand. The page **Translate** shows it per section under
  **Origin of the translations**, the API under `GET /api/projects/{id}/books/{book}/translations/en/topics/{topic}/log`, both only for accounts that may edit the book. Comments carry this information themselves (table `comment_languages`).
  The server log contains direction, model, prompt version and a fingerprint of the source, but neither texts nor names. The prompt version is a fingerprint of the prompt and changes with it.

The code is in `app/both_ways.py` and `app/translate.py`.

## Concept model

Every book has the page **Concept model** with concepts, kinds and relations, as a table and as a graph, in German and English. Anyone who edits the complete documentation may maintain it.
A JSON file can be read in there; `tools/beispiel/begriffe.json` shows the format. What has been read in is a suggestion until someone confirms it.
`python tools/beispiel.py --begriffe` adds the example to the project “docsi-F14”. Further languages are in `app/languages.py`.

## Comparison with GitLab or GitHub

On the **Compare** page (through the Projects page), docsi fetches the state of a branch and creates a **delta sheet** for it: the change in the code on the left,
the effect on the documentation and a suggestion next to it. What does not fit any chapter is listed as well.

- **Connect**: enter address, branch and access key, which only administrators may do. GitLab: project access token with the role Reporter and the scope `read_api`.
  GitHub: fine-grained token for this repository only with “Contents: Read”. Public repositories need none.
- **Fetch new version**: on click. Without a connection it also works with a ZIP on the Projects page.
- **What is compared**: settings, endpoints, ports, dependencies, database tables, switches and modules, without AI. They are recognised best in Python, in other
  languages through common notations. Other changes are explained by `LLM_MODEL`, which also looks for the places affected; the changed lines go to your AI server for this.
- **Counter**: “Documented” only applies if it is really in the text. Open points stay open until they are in the text or someone marks them as not relevant with a reason.
- **Archive**: Once nothing is open, the sheet can be closed. After that it cannot be changed. Export as PDF and Excel is possible at any time.
- **Rights**: Anyone who edits the complete documentation may compare. Delta sheets are never part of a release.
- **Security**: The code is only read, never executed. docsi does not read files with credentials such as `.env` or keys. The app never shows the access key
  again. It is stored in `data/docsi.db` together with the code read last, and so also in every backup. `REPO_HOSTS` limits the servers from which docsi may fetch.
- **Own certificate authority**: mount the PEM file into the container and give its path in `REPO_CA_FILE`.

## Taking over existing documentation

On the **Compare** page, a Word file (`.docx`), an HTML page or a ZIP with HTML pages and images can be uploaded. This also creates a delta sheet, with one
row per section of the file. docsi suggests the matching chapter, directly if the title is the same, otherwise with `LLM_MODEL`. You take over what fits, one by one or together.

- **Wording**: Text, lists, tables and images stay as they are. If the chapter already has text, the new text is added after it.
- **What is missing**: Formulas become plain text, footnotes are at the end of the section. Word comments, headers and footers, Word charts and images in the formats EMF, WMF or GIF are
  not taken over. The sheet names what is affected in your file.
- **Security**: The file is only read. Macros and scripts do not run, and docsi does not load images from the internet.

## Results from meetings (bloodhound)

[bloodhound](https://github.com/LilianDK/bloodhound-f14) finds decisions, requirements and risks in minutes and sends selected ones to the **inbox**.
docsi looks for the places affected in all books, also in tables and code, and classifies them: contradicts, already there, affects, new.
A person always decides whether to change, refer or reject.

- **Connect**: open the inbox (through the Projects page), create a key, enter it in bloodhound as `DOCSI_API_KEY`, plus `DOCSI_URL`. The key may only deliver.
- **Rights**: Anyone who edits the complete documentation sees the inbox, and only places from books that the account may read.
- **Releases**: References to meetings exist only in the working version, never in a release, PDF, export, comparison or chat. `app/tests/test_inbox.py` checks this.
- **AI**: The embedding model and the comparison of words select a few places, `LLM_MODEL` judges them, one call per book. Without AI,
  the inbox shows places with the same words and claims no contradiction.
- **Measure the quality of the matches**: `python tools/treffer.py`, with the configured models `python tools/treffer.py --ki`.

## Limits

- The reference of classes and functions exists only for Python.
- The AI sees the README, signatures and the first line of the docstrings, not the source code. Beyond `LLM_MAX_CHARS` characters the material is
  shortened, and the app points this out.
- The app runs with exactly one process. For a backup, stop the app briefly and copy the folder `data`.
- Only run it over the network with HTTPS in front, otherwise passwords are transferred in plain text.

## Connecting an LLM

Any server with an OpenAI-compatible interface, e.g. Ollama, LM Studio or vLLM. It is configured in `.env`
(`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_VERIFY_TLS`), in the cluster through the Helm values `llm.*`.

Start Ollama alongside as a container:

```bash
docker compose --profile ollama up -d
docker compose exec ollama ollama pull gemma4
docker compose exec ollama ollama pull bge-m3     # writing aid
```

By itself, Ollama shortens long requests without an error message. That is why there is a token limit under Projects › AI › “AI and search settings”
(suggestion 16,384). docsi sends it with every request through `/api/chat` and visibly rejects what is too long. For servers
without this interface, e.g. vLLM, enter the limit of the server there; docsi splits texts accordingly. Without a value, the limit of the loaded model applies for Ollama,
otherwise `LLM_MAX_CHARS`.

While you edit, the writing aid reports duplicate paragraphs and suggests links, always within one book only. With a small
embedding model (`LLM_EMBED_MODEL`, default `bge-m3`) it also finds the same statement in other words; without it, it only compares
words. If Ollama runs directly on the computer, `ollama pull bge-m3` is enough. What currently applies is shown on the Projects page under AI.
Asking the AI about a hint uses the large model (`LLM_MODEL`): it judges the match and suggests a solution.
The app measures the threshold for each model with the examples in `app/similar_examples.json`.
The check before a release searches the whole book with the same means. Above 1,500 paragraphs it only compares words, and says so.

**Ask this book** looks for the matching passages in large books (`app/rag.py`): by words, by meaning (`LLM_EMBED_MODEL`) and through
the concept model. There it recognises concepts of the question, also synonyms, and follows their relations. Only what is confirmed and what
the book may show counts. Everything can be changed under Projects › AI › “AI and search settings” and checked there with a test field, with and without
the concept model side by side. The AI reads books of up to 8,000 characters completely.

docsi suggests new terms that appear more often in the documentation in the inbox (`app/new_terms.py`).

A reranker is a small model of its own that puts the matches in a new order. It needs a server with `/v1/rerank`, which Ollama does not offer.
For example llama.cpp: `llama-server -m bge-reranker-v2-m3.gguf --reranking --port 8012`, then `LLM_RERANK_BASE_URL=http://localhost:8012/v1`.
It works the same way with vLLM. Without a server the step is skipped, or the answer model takes it over (slower).
`python tools/fragen.py --ki` measures with 26 sample questions how often the right place is found.

The writing aid also watches for clear language, loosely based on the tip “80 % of the way to ASD-STE100”: short sentences, one instruction per sentence, active voice, one word
for one thing. Counting works without AI (`app/style.py`), rephrasing uses the large model. Drafts of the AI follow the same rules
(`STYLE` in `app/llm/prompts.py`). Which words apply is listed per project on the word list page. This is not a check against the standard.

Tracing with Langfuse is off until `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set. It records every call to the AI with duration,
tokens and errors. Texts only go there with `LANGFUSE_LOG_CONTENT=true`.

## Development

```bash
pip install -r app/requirements-dev.txt
(cd app && python -m pytest -q)
(cd app && DATA_DIR=../data uvicorn main:app --port 8770 --reload)
```

Test without a model: `uvicorn tools.mock_llm:app --port 11999`, plus `LLM_BASE_URL=http://localhost:11999/v1` and `LLM_MODEL=mock`.

- **Chapters and sections**: `app/book_template.py` is the template for new books and for all whose structure nobody has changed.
- **Version**: raise `app/VERSION` and add to `app/RELEASE_NOTES.md` (German) and `app/RELEASE_NOTES.en.md` (English).
- **Diagrams**: a code block ```` ```mermaid ```` in the text, drawn in the browser (`static/js/diagrams.js`, `static/vendor/mermaid.min.js`). Title and description are in
  `accTitle` and `accDescr`. `python tools/beispiel.py --diagramme` puts examples into the project “docsi-F14”.
- **SBOM**: after every new version, every new package and every new file in `static/vendor`, run `python3.12 tools/sbom.py` and
  commit `app/sbom.cdx.json` and `app/constraints.txt` as well. A test reports when it is outdated.

## Operation in the cluster

On every push to `main`, `docker-hub.yml` builds the image, uploads it to Docker Hub and writes the tag into
`charts/docsif14/values-prod.yaml`. Argo CD does the rest ([`argocd/application.yaml`](argocd/application.yaml)).
Setup, Langfuse, backup and restore: [`docs/cluster.md`](docs/cluster.md).

## Licence

MIT, see [LICENSE](LICENSE).

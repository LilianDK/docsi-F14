# Release Notes

<!-- English version of RELEASE_NOTES.md, shown in the app when the interface is in English. Same versions, newest at the top.
     Structure: "## section", "### version", bullet points with "- ", otherwise a paragraph. -->

## Summary

docsi-F14 captures Python projects completely and keeps the documentation as books: one complete documentation and one book per audience. An AI model on the internal infrastructure helps with writing; there is no connection to a public cloud.

## Versions

### 0.29.0

- German and English now have equal rank: if you change an English paragraph on the page “Translate”, “Save, also in German” changes the original as well. The AI transfers the change and replaces the German paragraph. “Save only the English text” leaves the German text as it is.
- Comments appear in the language of the interface. The original can be opened below them.
- Every translation says where it comes from: source text, direction, time, model, prompt version and person.
- Correction: a chapter with a comment on a marked passage could not be opened (“The app could not start”).

### 0.28.0

- The window “What's new in docsi” now also shows the release notes in English when the interface is in English.
- README and guides in the repository are now in English.

### 0.27.7

- **Documentation of KIMS-F14 updated to version 0.25.0.** New are the sections “Auf Deutsch und Englisch arbeiten” (working in German and English) and “Folie und Zweiseiter” (slide and two-pager), and the images show the new design. Where the project KIMS-F14 already exists, it stays unchanged.

### 0.27.6

- **Documentation of KIMS-F14 is included**, as complete documentation and as a book for end users, as of version 0.19.0. docsi creates it with release 1 at the next start. If a project with the name already exists, it stays unchanged.

### 0.27.5

- Nothing changes in the use of the app. In the source code, every data field now says what it means. The data catalogue of KIMS-F14 reads this from there.

### 0.27.4

- At the top of every page there is now a notice that docsi-F14 is a prototype and that user-centred tests are running.

### 0.27.3

- Documentation of quackflow-F14 supplied with the app: it now names version 1.16.2 with the updated packages. Projects already created stay unchanged. If you want the new version, import it as a project file on the “Projects” page.

### 0.27.2

- **Security**: The packages for the web server and file uploads have been updated (FastAPI, Starlette, uvicorn, python-multipart). This fixes 14 known vulnerabilities. Nothing changes in the use of the app.

### 0.27.1

- Documentation supplied with the app extended: versions of the packages in all seven, plus the view “All profiles” in firefly-ARC and the image “Data maintenance” in hornet-ARC. Projects already created stay unchanged. If you want the extended version, import it as a project file on the “Projects” page.

### 0.27.0

- **Seven sets of documentation are included**: bloodhound-F14, emunutes-F14, firefly-ARC, hornet-ARC, leaper-ARC, probe-ARC and quackflow-F14. docsi creates them with release 1 at the first start. They are public versions without information on security and internal operation. If a project with the name already exists, it stays unchanged.
- **Hardened Docker image**: It is based on Docker Hardened Images, as with bloodhound-F14. The image contains no shell and no apt and no longer runs as root. GitHub starts and checks the image before every upload.
- With Docker Compose, the app now runs as user 65532 with a read-only file system. On Linux, the folder `data` must belong to this user, see README.

### 0.26.0

- **Project as a file**: Administrators save a project as a ZIP on the “Projects” page and import it into another docsi, for example from their own computer into the cluster. The import always creates a new project, existing ones stay unchanged.
- The file contains texts as Markdown, tables, images, cover pages, structure, layout and word list. Comments, accounts, rights, releases, translations, concept model and imported code are not included.
- **Projects supplied**: docsi creates what is in the image under `projekte/` once at startup, with release 1 for download. If the name already exists, nothing happens. Later updates do not change the projects, and deleted ones do not come back.

### 0.25.0

- **Audience “Interessenten” (prospects)**: a template on the “Audiences” page. For each audience you choose the outline: documentation according to the standard, a one-pager with one page or a product sheet with up to four pages. All texts stay saved when you switch.
- “Initial fill”, tasks and translation also apply to it. Here the AI writes in a promotional and clear way. It is instructed to take numbers, customer quotes and certificates only from the source and to mark what is missing with “Offen:” (open).
- **Layout editor**: Add, move, enlarge and hide blocks on a grid, with mouse or keyboard. There are title, key message, text, benefits, image, numbers, quote, key data, contact, logo and QR code.
- Format, margins, columns, spacing, colours, fonts, sizes, header and footer, background and logo can be set. Three templates are included, and you can save your own for all projects.
- The preview shows the same pages as the PDF. If the content does not fit on the intended pages, this is shown in red, and nothing is cut off. There are also hints for weak contrast and missing image descriptions.
- A release records the layout as well.
- The image descriptions are in the release and on the website, but not yet in the PDF.
- Fixed: The download as a website stopped if the book contained a diagram or image.

### 0.24.0

- **Translate books**: The AI transfers a book into English paragraph by paragraph, including headings, tables, captions and the cover page. Code, commands and link targets stay the same.
- A switch in the book and in the release changes between German and English and stays at the same place.
- Writing continues in German. If a paragraph changes, the AI only translates that one again, and the inbox names it. What you have improved by hand stays saved and serves as a template.
- On the “Translate” page, every translation is next to the original. If a number, a code, a link or a negation is missing in it, docsi says so. Until someone confirms a translation, it counts as machine-made.
- A release contains all languages, stating how much is translated and checked. PDF, website and Sphinx project are available in each of them.
- Texts in diagrams and images are not translated, and neither are comments.

### 0.23.0

- **Initial fill**: The AI writes the empty sections of a book once from the complete documentation, suited to the audience. You choose beforehand what it should write. Existing text always stays.
- What the AI writes is marked as a draft and names its sources until someone marks it as checked.
- **Tasks**: If the complete documentation changes, tasks for the other books appear in the inbox a few minutes after the last change. You take over the change, adapt it or give a reason why it does not affect the book.
- Format, punctuation and typing mistakes alone do not create a task. If you take a change back, the task disappears again.
- The check before a release names unchecked drafts and open tasks. They never go into a release.

### 0.22.1

- With `OPEN_ACCESS=true`, the app also runs in the network without a sign-in and without a setup code. Anyone who can reach the address may then do everything. By default the sign-in stays on.

### 0.22.0

- Before every release, docsi checks the whole book: similar and duplicate paragraphs, broken links, inconsistent terms, “Offen:” passages, open comments and delta sheets, missing product information and an expired support date.
- On click, the AI judges similar paragraphs: duplicate, contradiction or only related. For duplicates it suggests one version. For a contradiction, you decide which version stays.
- You resolve every point directly on the page or leave it as it is with a reason. The reason is shown at the release, visible to everyone who may also read the working version.
- Empty sections, unclear sentences and abbreviations without an explanation are only hints. The comparison with the last release follows as before.

### 0.21.0

- New chapter “Softwarebestandteile (SBOM)” (software components) from templates, which you add on the “Structure” page. While editing, you import a file there: CycloneDX or SPDX as JSON, alternatively lock files.
- docsi puts the components into the book as a table with name, version, licence, manufacturer and kind of integration. What the file does not say is shown as “unknown”. Nothing goes to the internet for this.
- A release records table and file. The comparison shows new, removed and changed components. The list is also in PDF, website and Sphinx project, and “Ask this book” finds it.
- Tables with more than 40 rows now have a search and scroll within themselves.

### 0.20.0

- The dachshund now consists of fine dots in one colour. When it runs, tail and back dissolve into dots, and when it lies down they gather again.
- Shape, colour and size are in the folder `static/design`. “Dachshund: sit!” stops it as before, and anyone who has set less motion in the system sees it lying down.

### 0.19.0

- On the “Structure” page, further chapters can be added from templates, in every book separately.
- “Konzepte” (concepts) contains concepts for security, permissions, data protection, deletion, backup, emergencies and logging, each with guiding questions and a suitable table to insert.
- “Produktangaben” (product information) contains information for products that you pass on to others. The topics follow Annex II of Regulation (EU) 2024/2847. This does not replace a legal review.
- Here too, the AI does not invent deadlines or people responsible. It is to mark what is missing with “Offen:”.

### 0.18.0

- The structure of a book can be changed, on the “Structure” page on the left in the book: add, rename, move and take out chapters and sections, with mouse or keyboard.
- Sections can be turned into chapters and the other way round. The kind, for example instructions or explanation, can be chosen. The last step can be undone.
- What has been taken out keeps its text and comments and can be added again. It does not go into a release. docsi shows how many links lead nowhere because of it.
- The comparison before a release names moved, new and dropped sections and a changed kind.

### 0.17.0

- A release can be downloaded as a website, in the list of releases and in the release itself. Unpacking it and opening `index.html` is enough, without a server and internet.
- The website contains cover page, changes, all chapters, images, indexes, search and a light and dark mode. Comments and names of editors are not included.
- For changed diagrams, PDF and website now show the figure with its title instead of its source text.
- New terms: The AI also judges open suggestions again if another form of the same word had already been filtered out. “Version” and “Versionen” now count as one word.

### 0.16.0

- The interface is now also available in English. You can switch it under “More” and on the sign-in page, per browser. Books, PDF and export stay in their language.
- Screen readers speak the text of the documentation in German even with an English interface.
- For new terms, docsi combines singular and plural, also with an umlaut as in “Stand” and “Stände”.
- The AI receives several passages for explaining a new term. Copied sentences no longer count as an explanation. It judges open suggestions again once.

### 0.15.1

- The token limit of the AI can be set in docsi, under Projects at AI on the page “AI and search settings”. For Ollama, docsi sends the value with every request, and nothing changes on the AI server.
- A check shows whether the value works on the computer, how long the answer takes and whether the model fits into the graphics memory.
- docsi splits texts according to this limit. What still does not fit is reported instead of being shortened silently.
- For the AI draft, the hint about shortened material now also appears if only the complete documentation was too long.
- For other AI servers, for example vLLM, the value serves as the known limit.

### 0.15.0

- If new terms appear more often in the documentation, docsi asks in the inbox: add them, assign them to an existing concept or ignore them. Ignored ones do not come back.
- The AI filters out everyday words and suggests an explanation. Without AI, only conspicuous words such as “Delta-Sheet” or “LLM_MODEL” appear.
- A release now contains the concept model of its book, with explanations and relations, also in the PDF and in the Sphinx project. It only holds what is confirmed and not merely planned.
- The comparison names concepts that are new, have changed or have been dropped.
- “Ask this release” uses the concept model that was frozen with the release.

### 0.14.1

- The “Releases” page is now a simple list across all projects that an account may read: release, project, book, date and downloads, newest at the top.
- The list can be filtered by project and book. PDF and Sphinx project are available directly from the row.
- The name of a PDF file starts with the project.
- Note and changes of a release are in the release itself.
- “Ask this book” now only reads books of up to 8,000 characters completely. More often does not fit into the context window of small models.

### 0.14.0

- In large books, “Ask this book” now searches by words, by meaning and through the concept model. It recognises synonyms and follows the confirmed relations.
- New page for the search settings for administrators, under Projects at AI. All parts can be changed there: length of the passages, models, relations, reranker and how much goes to the AI.
- A test field shows every step for a question with its matches, with and without the concept model side by side.
- A reranker can be connected (`LLM_RERANK_BASE_URL`). Without a server of its own, the answer model can take over this task.
- “Ask this book” can be limited to chapters and, if you like, also reads the comments or only them. Comments exist only in the working version.
- Below the answer you see from which sections the passages read come.

### 0.13.0

- Existing documentation can be uploaded from Word, HTML or a ZIP with HTML pages and images. This creates a delta sheet with one row per section.
- docsi suggests the matching chapter for each section. You can take over sections one by one, changed or together. Wording, tables and images stay as they are.
- The sheet names what could not be taken over under “Notes on the file”.
- The page “Code comparison” is now called “Compare”.

### 0.12.0

- A project can be connected to a repository: GitLab, also on your own server, or GitHub. “Fetch new version” reads the branch, and nothing is executed.
- Every state creates a delta sheet: change in the code, effect on the documentation and a suggestion that can be taken over on click. What does not fit any chapter is listed as well.
- A counter shows how many changes are documented, open or not relevant. Documented means that it is really in the text.
- Delta sheets stay archived. A closed sheet cannot be changed and records who decided what. Export as PDF and Excel.
- A state imported as a ZIP also creates a delta sheet. Individual Python files do not, because they are not a complete state.

### 0.11.0

- Every book has the page “Concept model”: concepts, their kinds and relations, as a table or as a graph.
- Concepts apply to the whole project and have a name, synonyms and an explanation in each language. German and English are set up.
- A book only shows the concepts that appear in it. It can hide concepts or explain them differently.
- Kinds, kinds of relations, concepts and relations can be changed or imported from a file. What has been imported is a suggestion until someone confirms it.
- The writing aid, the AI and the list of abbreviations also use confirmed concepts.
- The concept model belongs to the working version and is not yet in releases.

### 0.10.1

- Delete projects: You type the project name to confirm. The project then stays in the trash for 30 days and can be restored with all texts, comments and releases.
- A project can also be deleted from the trash for good immediately. Only administrators may do either.
- Behind the comment bar there is a translucent area so that it stands out from the text. The handle for it can now also be seen when it is collapsed.
- Inbox: A suggested change by the AI no longer leaves out rows.

### 0.10.0

- Tables are now numbered throughout the book, just like figures. A new table immediately gets a caption from the heading of the section, which can be changed.
- Every book has the page “Indexes” with all figures, tables and abbreviations. It is also in the release, in the PDF with page numbers and in the export to Sphinx.
- You maintain abbreviations in the word list: short form, full word and an explanation. The word list also names abbreviations from the text that have no entry yet.
- While reading, an abbreviation has a dotted underline at its first place in every section. Pointing, tapping or the tab key shows the explanation, and Escape hides it.
- A release records the abbreviations as they applied at that time.
- Inbox: An unreadable answer of the AI for one book no longer discards the results of the other books.

### 0.9.1

- The AI answers faster and no longer stops in the middle of the text. It no longer thinks for a long time before the answer. `LLM_REASONING_EFFORT` sets how much it thinks.

### 0.9.0

- Images in the text: choose “Add image” while editing, drag an image into the text or paste it with Ctrl+V. PNG, JPG, WebP and SVG are possible. Photos lose their location and other hidden information.
- Draw yourself with draw.io, directly in docsi. It runs completely on your own server and in an isolated frame, and nothing goes to the internet. Finished drawings can be changed at any time.
- Images and diagrams are already visible while writing, are numbered together and can be moved up and down. A double click opens them. They are included in the release, in the PDF and in the export to Sphinx.
- SVG files are cleaned when uploaded: no scripts and no references to the outside.
- draw.io itself is designed for mouse and screen. Anyone working with a keyboard or screen reader uses “Add diagram” with Mermaid as text.

### 0.8.0

- Text can be formatted: bold, italic, underlined, struck through, five text colours and five backgrounds, plus subheadings, lists, code blocks and boxes for note, tip and caution. Select text and a small bar appears.
- While you write, the text already looks like the finished one. With the keyboard: Ctrl+B, Ctrl+I and Ctrl+U, and Alt+F10 opens the bar. Text pasted from Word and web pages keeps bold, lists and links, while foreign fonts and colours are dropped.
- The formatting also appears in the release, in the PDF and in the export to Sphinx. When two releases are compared, the words count. If only the formatting has changed, this is stated there.
- The colours are in `theme.css` at `--ink-…` and `--wash-…`, easy to read in light and dark.

### 0.7.9

- Diagrams with Mermaid: Choose “Add diagram” while editing, adapt a template and see the picture immediately. There are processes, components, sequences, data models, states and C4.
- Every diagram automatically gets a number, plus a title and a description for screen readers. It adapts to light and dark, can be enlarged and is included in the release and in the PDF.
- Drawing happens only in the browser, nothing goes to an external service. The set of colours is in `theme.css` at `--figure-…`.

### 0.7.8

- The version of docsi is at the bottom of the menu. A click on it shows what is new and what docsi consists of: all components with version and licence, plus the SBOM for download. A dot appears there after an update.
- New page “Inbox”: bloodhound can send results from meetings. docsi looks for the places affected and shows contradictions, and you decide. References to meetings exist only in the working version, never in a release.

### 0.7.7

- Code blocks have a symbol for copying at the top right, in texts, releases and answers of “Ask this book”. They stand out more clearly from the background.
- SBOM in the format CycloneDX (created by `tools/sbom.py`) with all Python packages, libraries and fonts. A test reports when it is outdated. The container image gets exactly these versions (`constraints.txt`).
- Langfuse now also records the vectors of the writing aid and errors. Texts are only included if `LANGFUSE_LOG_CONTENT=true` is set.
- Chart for the cluster: daily backup to its own storage, more memory, access to private images. Operation without a sign-in is permanently switched off there.

### 0.7.6

- The text uses the space next to the menu. If you prefer short lines, choose “Narrower text” under “More”.
- Tidied up: writing aid and styles are spread over smaller files. A release now only contains fields that are explicitly listed. The use of the app is unchanged.

### 0.7.5

- “Endnutzer” (end users) and “Auditor” are available as audiences from the beginning, with a finished description for the AI. Existing installations get “Endnutzer” added once. Both can be renamed, adapted and removed.
- `tools/beispiel.py` creates a project “docsi-F14” with sample documentation about the app itself.

### 0.7.4

- Smaller font and tighter spacing. Sizes are in `theme.css` and follow the font size in the browser.
- The text is in the middle of the free space. The comments on the right only appear if there are open ones. Tables and code may be wider than the text.
- Resolved comments are no longer yellow in the text. When you comment, the selection snaps to whole words.
- The comment column can be collapsed completely and then stays closed, also while writing. Only the number of open comments remains at the edge.
- The dachshund is half as big (`--dackel` in `theme.css`) and no longer lies on text or buttons.

### 0.7.3

- On your own computer, the app can run without a sign-in (`LOCAL_ACCOUNT`), only through localhost. You can then switch between the accounts at the top right.
- A book as the symbol in the browser tab, replaceable in the folder `design`.
- The active chapter in the bar is marked without a line at the edge.

### 0.7.2
- A section that is too long is no longer lost: the text stays, and the app says how long it may be at most
- The code is tidied up and divided into smaller files. Nothing changes in the use of the app

### 0.7.1
- Calmer interface: The text is on a light, single-coloured area up to the edge of the window. The pattern is only at the bottom and fades out upwards
- One header instead of two. Create release, account, light and dark and the dachshund are under “More”. Only your own animal is visible, a click on it shows the others
- DITA type and last change are shown while editing or when pointing at the heading. The comment column is closed as long as nothing is open, the magnifying glass opens the search in it
- The left bar can be collapsed, also with Ctrl+B
- The menu item “User” is now called “Audiences”, and the books “Dokumentation für …” (documentation for …). Finished releases keep their title

### 0.7.0
- Clear language when writing, following the tip “80 % of the way to ASD-STE100” by Andrej Karpathy: short sentences, one instruction per sentence, active voice, lists instead of long paragraphs. In instructions, 20 words per sentence serve as a guide, otherwise 25
- The writing aid immediately shows what deviates from this, at most three hints per section. “Rephrase” gets a suggestion from the AI, with before and after. If numbers, code, links or warnings are missing afterwards, this is stated
- Drafts of the AI follow the same rules
- New page “Word list”: which word applies in the project and which ones do not

### 0.6.2
- The left bar is flush with the window at the top, left and bottom, without a border and without a gap
- Books have a simple, single-coloured symbol. Shape and colours are in the folder `design`
- The glass look from 0.6.0 has been removed again, the areas are as plain as before

### 0.5.0
- Writing aid, “Ask the AI”: The large model says whether a paragraph is really a duplicate, only related or whether two passages contradict each other. For duplicates it suggests a shorter version with a link, with before and after

### 0.4.0
- Writing aid while editing: If a paragraph is already in the book in almost the same form, a line appears next to it and the hint on the right. Compare, replace with a link or hide
- Suggestions for links if a term is explained in another section
- New setting `LLM_EMBED_MODEL` (default `bge-m3`). Without the model, the writing aid only compares words

### 0.3.0
- Check before a release: comparison with the last release, removed text red, new text green, one below the other or side by side, tables cell by cell
- Tick off checked sections. Only the state that was visible in the comparison is frozen
- Changes in finished releases look the same

### 0.2.0
- New interface: books with numbered chapters on the left, opening image, light and dark mode, dachshund
- Sign-in with accounts. Rights apply per project and book: releases only, comment or edit
- Create and describe audiences under “User”. Each has its own book, and the description goes into the prompt
- Write together in the working version and comment on passages
- Releases: frozen states with a cover page and a list of changes, as a PDF or Sphinx project
- Tables with merged cells, colours and column widths, paste from Excel, read and output LaTeX
- Chat per book that only knows this book
- Comment column can be collapsed, search across all comments of a book with a filter for open and resolved
- Colours, fonts, images, name and logo in one place: app/static/design
- Patterned, slightly grey turquoise as the background, light and dark, files in design/bilder
- All corners rounded by at most 3 pixels, adjustable with --radius in theme.css
- Projects from 0.1.0 are not taken over, the code can be imported again

### 0.1.0
- Upload a Python project as a ZIP or individual files, the code is only read and never executed
- Complete reference and an overview of where descriptions are missing
- Have pages for users, admins and developers written by the AI and change them by hand
- Export as a Sphinx project, only with the selected audiences

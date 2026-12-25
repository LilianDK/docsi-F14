"""Ein Buch als fertiges Sphinx-Projekt (ZIP) ausgeben. Gebaut wird es auf dem eigenen Rechner: HTML, PDF oder EPUB."""
import io
import re
import zipfile
from collections import Counter
from pathlib import Path

import changes
import concepts
import figures
import languages
import links
import marks
import tables
from languages import say

CONF = """# Von docsi-F14 erzeugt
project = {name!r}
release = {version!r}
language = {language!r}
extensions = ["myst_parser"]
myst_enable_extensions = ["attrs_inline"]
suppress_warnings = ["misc.highlighting_failure"]   # Codeblock in einer Sprache, die Sphinx nicht kennt
html_static_path = ["_static"]
html_css_files = ["farben.css"]
exclude_patterns = ["_build", "README.txt"]
html_theme = "alabaster"
html_copy_source = False  # Quelltexte nicht mit ausliefern
"""

README = """Dokumentation bauen:

  pip install sphinx myst-parser
  sphinx-build -b html . _build/html

Danach _build/html/index.html öffnen. PDF (braucht LaTeX): sphinx-build -M latexpdf . _build
"""


def build_zip(name: str, book: dict, version: str, front: dict, delta: dict | None, inventory: dict | None,
              pictures: dict[str, tuple[bytes, str]] | None = None) -> bytes:
    """Genau ein Buch, als Working Version oder Release. front: Deckblatt. inventory: Referenz aus dem Code, nur auf Wunsch. pictures: id -> (Datei, Typ)."""
    title = f"{name}: {front['title']}"
    files = {"conf.py": CONF.format(name=title, version=version, language=languages.current()), "README.txt": README, "_static/farben.css": _colors()}
    entries = []
    if delta:
        files["aenderungen.md"] = _changes_page(delta)
        entries.append("aenderungen")
    topics = links.flat(book)
    known = {t["id"] for t in topics}
    shots = {i: f"bilder/{i}.{figures.SUFFIX[kind]}" for i, (_, kind) in (pictures or {}).items()}
    files |= {shots[i]: data for i, (data, _) in (pictures or {}).items()}
    order, counted = figures.numbers(book), tables.numbers(book)
    for chapter in topics:
        if chapter["parent"]:
            continue
        parts = [_topic(chapter, 1, known, shots, order, counted), *(_topic(t, 2, known, shots, order, counted) for t in topics if t["parent"] == chapter["id"])]
        files[f"kapitel/{chapter['id']}.md"] = f"---\ndita_type: {chapter['type']}\n---\n\n" + "\n".join(parts)
        entries.append(f"kapitel/{chapter['id']}")
    if lists := _lists_page(book, topics, order, counted):
        files["verzeichnisse.md"] = lists
        entries.append("verzeichnisse")
    if inventory:
        entries.append("referenz/index")
        files["referenz/index.md"] = "# Referenz aus dem Code\n\n" + _toctree([m["name"] for m in inventory["modules"]])
        for m in inventory["modules"]:
            files[f"referenz/{m['name']}.md"] = _module_page(m)
    picture = "deckblatt.png" if (front["picture"] or b"").startswith(b"\x89PNG") else "deckblatt.jpg"
    if front["picture"]:
        files[picture] = front["picture"]
    files["index.md"] = _front_page(front, picture) + _toctree(entries, numbered=True)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(path, content)
    return buffer.getvalue()


def _front_page(front: dict, picture: str) -> str:
    """Startseite mit den Angaben vom Deckblatt."""
    parts = [f"![]({picture})"] if front["picture"] else []
    parts += [f"# {_escape(front['title'])}", f"**{_escape(front['subtitle'])}**" if front["subtitle"] else ""]
    parts += [_escape(p) for p in re.split(r"\n\s*\n", front["text"])]
    parts += ["\\\n".join(f"{k}: {_escape(v)}" for k, v in front["rows"])]
    return "\n\n".join(p for p in parts if p) + "\n\n"


def _topic(topic: dict, level: int, known: set[str], shots: dict[str, str], order: dict[str, int], counted: dict[int, int]) -> str:
    """Abschnitt mit fester Sprungmarke. Links auf Fehlendes werden zu einfachem Text, sonst scheitert der Bau."""
    parts = tables.flow({**topic, "text": topic["text"].replace("\0", "")})
    text = "\n\n".join(f"\0{i}\0" if isinstance(p, dict) else p for i, p in enumerate(parts))

    def shot(f: dict, source: str) -> str:
        caption = _escape(f"{say('Abbildung')} {order.get(source, '')}" + (f": {f['title']}" if f["title"] else ""))
        alt = re.sub(r"\s+", " ", f["descr"] or f["title"] or say("Bild ohne Beschreibung"))
        parts.append(f"```{{figure}} ../{shots[f['file']]}\n:alt: {alt}\n\n{caption}\n```" if f["file"] in shots else f"*{caption} {say('fehlt')}.*")
        return f"\n\n\0{len(parts) - 1}\0\n\n"

    text = figures.replace(text, shot)
    text = links.LINK.sub(lambda m: m[1] if m[2][0] == "#" and m[2][1:] not in known else m[0], text)
    text = re.sub("\0(\\d+)\0", lambda m: _part(parts[int(m[1])], known, counted), _formatted(_headings(safe_markdown(text), level + 1)))
    return f"({topic['id']})=\n{'#' * level} {_escape(topic['title'])}\n\n{text or '*' + say('Noch kein Text.') + '*'}\n"


def _lists_page(book: dict, topics: list[dict], order: dict[str, int], counted: dict[int, int]) -> str:
    """Abbildungs-, Tabellen- und Abkürzungsverzeichnis. Leer, wenn es nichts zu zeigen gibt."""
    pictures = {n: (topic, title) for topic in reversed(topics) for source, title in figures.titles(topic["text"]) for n in [order[source]]}
    grids = {counted[id(t)]: (topic, tables.label(t, counted[id(t)])) for topic in topics for t in topic.get("tables", [])}
    named = {n: (topic, f"{say('Abbildung')} {n}" + (f": {title}" if title else "")) for n, (topic, title) in pictures.items()}
    parts = []
    for name, found in (("Abbildungen", named), ("Tabellen", grids)):
        if found:
            parts += [f"## {say(name)}", "\n".join(f"- [{_escape(' '.join(text.split()))}](#{topic['id']})" for _, (topic, text) in sorted(found.items()))]
    if book.get("abbr"):
        rows = (f"- **{_escape(a['short'])}**: {_escape(a['long'])}" + (f". {_escape(a['note'])}" if a["note"] else "") for a in book["abbr"])
        parts += ["## " + say("Abkürzungen"), "\n".join(rows)]
    if book.get("concepts"):
        rows = ("- **" + _escape(e["name"]) + "**" + (f" ({_escape(e['short'])})" if e["short"] else "") + (f": {_escape(e['note'])}" if e["note"] else "")
                + (f"  \n  *{_escape(', '.join(e['links']))}*" if e["links"] else "") for e in concepts.glossary(book["concepts"], languages.current()))
        parts += ["## " + say("Begriffe"), "\n".join(rows)]
    return "\n\n".join(["# " + say("Verzeichnisse"), *parts]) + "\n" if parts else ""


def _part(part, known: set[str], counted: dict[int, int]) -> str:
    return tables.to_rst(part, known, counted[id(part)]) if isinstance(part, dict) else part


def _colors() -> str:
    """Farben und Striche für die HTML-Ausgabe, helle Werte aus design/theme.css."""
    theme = (Path(__file__).parent / "static/design/theme.css").read_text(encoding="utf-8")
    rules = [f".{kind}-{name} {{ {what}: {re.search(rf'--pdf-{kind}-{name}: ([^;]+);', theme)[1]}; }}"
             for kind, what in (("ink", "color"), ("wash", "background")) for name in marks.INKS]
    return "\n".join([*rules, ".unter { text-decoration: underline; }", ".durch { text-decoration: line-through; }", ".unter.durch { text-decoration: underline line-through; }"]) + "\n"


def _formatted(text: str) -> str:
    """docsi-Schreibweise in die von MyST: Farbe wird [Text]{.ink-rot}, ein Kasten eine Admonition. Codeblöcke bleiben, wie sie sind."""
    out, fence, box = [], "", None

    def close() -> None:
        nonlocal box
        if box and any(row.strip() for row in box[1:]):   # Sphinx lehnt leere Kästen ab
            out.extend([f"```{{{box[0]}}}", "", *box[1:], "```"])   # Leerzeile: sonst gilt ein : am Anfang als Option
        box = None

    for line in text.split("\n"):
        mark = re.match(r"\s*(`{3,}|~{3,})\s*([\w+#.-]*)", line)
        if fence:   # Zäune immer in reiner Form: Was docsi als Code liest, muss auch MyST als Code lesen
            ends = mark and mark[1].startswith(fence)
            out.append(fence if ends else line)
            fence = "" if ends else fence
            continue
        if mark:
            close()
            fence = mark[1]
            out.append(fence + mark[2])
            continue
        tone = re.match(r">\s*\[!(\w+)\]\s*$", line)
        if tone and tone[1].lower() in marks.TONES:
            close()
            box = [marks.TONES[tone[1].lower()]]
            continue
        if box and line.startswith(">"):
            box.append("".join(_piece(p) for p in marks.pieces(re.sub(r"^>\s?", "", line))))
            continue
        close()
        plain = line.startswith("\\") and marks.START.match(line)
        lead = "\\" if plain else re.match(r"(?:#{1,6}\s+|\s*(?:[-*•]|\d{1,4}[.)])\s+|\s+)?", line)[0]
        out.append(lead + "".join(_piece(p) for p in marks.pieces(line[len(lead):])))
    close()
    return "\n".join(out + [fence])


def _piece(p: dict) -> str:
    text = p.get("raw") or (f"`{p['t']}`" if p.get("m") else _escape(p["t"]))
    names = [f".{kind}-{p[key]}" for key, kind in (("c", "ink"), ("g", "wash")) if p.get(key)] + [n for key, n in (("u", ".unter"), ("s", ".durch")) if p.get(key)]
    sign = "**" * bool(p.get("b")) + "*" * bool(p.get("i"))
    if sign and text.strip():
        inner = text.strip()
        text = text.replace(inner, sign + inner + sign[::-1], 1)
    return f"[{text}]{{{' '.join(names)}}}" if names and not p.get("raw") else text


def _headings(text: str, top: int) -> str:
    """Zwischenüberschriften unter die Überschrift des Abschnitts einordnen, ohne Ebenen zu überspringen. Code bleibt, wie er ist."""
    lines, fence, levels = [], "", []
    for line in text.split("\n"):
        mark = re.match(r"\s*(`{3,}|~{3,})", line)
        if mark:
            fence = "" if fence and mark[1].startswith(fence) else fence or mark[1]
        found = None if fence else re.match(r"(#{1,6})\s+(.*)", line)
        if found:
            depth = len(found[1])
            levels = [d for d in levels if d < depth] + [depth]
            line = f"{'#' * min(top + len(levels) - 1, 6)} {found[2]}"
        lines.append(line)
    return "\n".join(lines).strip()


def _summary(delta: dict) -> str:
    if languages.current() == languages.MAIN:
        return delta["summary"]
    count = Counter(k for e in delta["list"] for k in e["kinds"])
    return ", ".join(f"{count[k]} {say(name).lower()}" for k, name in changes.KINDS.items() if count[k])


def _changes_page(delta: dict) -> str:
    rows = [f"# {say('Änderungen gegenüber Release')} {delta['from']['n']}\n", (_summary(delta) or say("Keine Änderungen an den Abschnitten")) + ".\n"]
    if delta["cover"]:
        rows.append(say("Das Deckblatt wurde geändert.") + "\n")
    if delta.get("layout"):
        rows.append(say("Das Layout wurde geändert.") + "\n")
    if delta.get("abbr"):
        rows.append(say("Das Abkürzungsverzeichnis wurde geändert.") + "\n")
    if delta.get("concepts"):
        rows.append((_escape(changes.concepts_text(delta["concepts"])) if languages.current() == languages.MAIN else say("Das Begriffsmodell wurde geändert.")) + "\n")
    if delta["title"]:
        rows.append(f"{say('Das Buch hieß vorher')} „{_escape(delta['title'])}“.\n")
    marks = {"": "{}", "del": f"[{say('entfernt')}: {{}}]", "ins": f"[{say('neu')}: {{}}]"}
    for e in delta["list"]:
        title = _escape(e["title"] if e["nr"] else e["was"]["title"])
        rows.append(f"**{f'[{title}](#{e["id"]})' if e['nr'] else title}** ({', '.join(say(changes.KINDS[k]) for k in e['kinds'])})\n")
        if e["was"] and e["nr"] and e["was"]["title"] != e["title"]:
            rows.append(f"{say('Hieß vorher')} „{_escape(e['was']['title'])}“.\n")
        rows += [_block("".join(marks[p["op"]].format(p["t"]) for p in line), "text") for line in e["lines"]]
    return "\n".join(rows)


def safe_markdown(text: str) -> str:
    """MyST-Direktiven wie ```{include} entschärfen: KI-Text darf beim Bauen keine Dateien einbinden."""
    text = re.sub(r"([`~:]{3,})[ \t]*\{[^}\n]*\}?", r"\1text", text)
    return re.sub(r"^([ \t]*[`~]{3,})[ \t]*mermaid[ \t]*$", r"\1text", text, flags=re.M)   # Sphinx zeichnet ohne Erweiterung keine Diagramme


def _toctree(entries: list[str], numbered: bool = False) -> str:
    return "```{toctree}\n:maxdepth: 2\n" + (":numbered:\n" if numbered else "") + "\n" + "\n".join(entries) + "\n```\n"


def _escape(text: str) -> str:
    return re.sub(r"([\\`*_{}\[\]<>#$])", r"\\\1", text)


def _block(text: str, language: str) -> str:
    """Codeblock, dessen Zaun länger ist als jeder Zaun im Text."""
    fence = "`" * max(3, *(len(run) + 1 for run in re.findall(r"`+", text)), 3)
    return f"{fence}{language}\n{text}\n{fence}\n"


def _module_page(module: dict) -> str:
    parts = [f"# {_escape(module['name'])}\n", f"Datei: `{module['path']}`\n"]
    parts.append(_block(module["doc"], "text") if module["doc"] else "*Ohne Beschreibung.*\n")
    for item in module["items"]:
        if item["public"]:
            parts.append(f"## {item['kind']} {_escape(item['name'])}\n\n" + _block(item["signature"], "python"))
            parts.append(_block(item["doc"], "text") if item["doc"] else "*Ohne Beschreibung.*\n")
    return "\n".join(parts)

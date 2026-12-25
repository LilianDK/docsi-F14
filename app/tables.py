"""Tabellen eines Abschnitts. Dasselbe Format und dieselben Regeln wie in der Oberfläche (static/js/tables.js).

Eine Tabelle ist {caption, head, widths, wide, rows}. Eine Zelle ist {t: Text, c/r: verbundene Spalten/Zeilen,
a: "c"|"r" Ausrichtung, b: fett, m: Code, f: Farbe 1 bis 5} oder None, wenn eine verbundene Zelle den Platz einnimmt.
Der Absatz [Tabelle 2] setzt die zweite Tabelle an diese Stelle, alle übrigen folgen am Ende.
"""
import re
import unicodedata

import languages
import links
import marks

MAX_ROWS, MAX_COLS, MAX_CHARS = 2000, 60, 1_000_000
SPOT = re.compile(r"\s*\[Tabelle (\d+)\]\s*", re.I)
_DIVIDER = re.compile(r"\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*")


class TableError(ValueError):
    """Eine Tabelle ist zu groß oder kaputt."""


def _whole(value, low: int, high: int) -> int:
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) < 1e9
    return max(low, min(int(value) if ok else low, high))


def norm(table: dict) -> dict:
    """Bringt eine Tabelle in Form. Danach ist sie ein lückenloses Rechteck, und jede Verbindung geht auf."""
    source = table.get("rows")
    if not isinstance(source, list) or not all(isinstance(r, list) for r in source) or len(source) > MAX_ROWS \
            or any(len(r) > MAX_COLS for r in source):
        raise TableError(f"Eine Tabelle darf höchstens {MAX_ROWS} Zeilen und {MAX_COLS} Spalten haben.")
    source = source or [[{"t": ""}]]
    width = max(1, *(len(r) for r in source))
    grid = [[False] * width for _ in source]     # False = noch frei
    for i, row in enumerate(source):
        for j, raw in enumerate(row):
            if grid[i][j] is not False or not isinstance(raw, dict):
                continue
            cell = {"t": str(raw.get("t") or "")}
            cols, rows = _whole(raw.get("c"), 1, width - j), _whole(raw.get("r"), 1, len(source) - i)
            cols = next((k for k in range(1, cols) if grid[i][j + k] is not False), cols)
            cell |= {k: n for k, n in (("c", cols), ("r", rows)) if n > 1}
            if raw.get("a") in ("c", "r"):
                cell["a"] = raw["a"]
            cell |= {k: 1 for k in ("b", "m") if raw.get(k)}
            if fill := _whole(raw.get("f"), 0, 6) % 6:
                cell["f"] = fill
            for a in range(i, i + rows):
                grid[a][j:j + cols] = [None] * cols
            grid[i][j] = cell
    covered = {(a, b) for i, row in enumerate(grid) for j, c in enumerate(row) if c
               for a in range(i, i + c.get("r", 1)) for b in range(j, j + c.get("c", 1))}
    grid = [[c if c or (i, j) in covered else {"t": ""} for j, c in enumerate(row)] for i, row in enumerate(grid)]
    head = _whole(table.get("head"), 0, len(grid))
    for i, row in enumerate(grid):   # Kopf und Inhalt teilen sich keine verbundene Zelle
        if i < head:
            head = max(head, *(i + c.get("r", 1) for c in row if c), 0)
    widths = table.get("widths")
    fits = isinstance(widths, list) and len(widths) == width and all(type(w) in (int, float) and 0 < w <= 100 for w in widths)
    return {"caption": str(table.get("caption") or "")[:300], "head": head, "widths": widths if fits else [], "wide": bool(table.get("wide")), "rows": grid}


def norm_all(tables: list[dict]) -> list[dict]:
    result = [norm(t) for t in tables]
    if sum(len(c["t"]) for t in result for r in t["rows"] for c in r if c) > MAX_CHARS:
        raise TableError("Die Tabellen dieses Abschnitts sind zu groß.")
    return result


def lines(table: dict) -> list[str]:
    """Reiner Text, Zeile für Zeile: für Vergleich, Chat und Prompt."""
    rows = [table["caption"], *(" | ".join(c["t"] for c in r if c) for r in table["rows"])]
    return [r for r in rows if r.strip()]


def paragraphs(text: str) -> list[str]:
    """Absätze. Leerzeilen in einem Codeblock trennen nicht."""
    result, block, fence = [], [], ""
    for line in text.split("\n"):
        mark = re.match(r"\s*(`{3,}|~{3,})", line)
        if mark:
            fence = "" if fence and mark[1].startswith(fence) else fence or mark[1]
        if line.strip() or fence:
            block.append(line)
        elif block:
            result.append("\n".join(block))
            block = []
    return result + (["\n".join(block)] if block else [])


def flow(topic: dict) -> list:
    """Absätze (str) und Tabellen (dict) in Lesereihenfolge."""
    tables, used, result = topic.get("tables", []), set(), []
    for p in paragraphs(topic["text"]):
        spot = SPOT.fullmatch(p)
        n = int(spot[1][:6]) - 1 if spot else -1
        if 0 <= n < len(tables) and n not in used:
            used.add(n)
            result.append(tables[n])
        else:
            result.append(p)
    return result + [t for n, t in enumerate(tables) if n not in used]


def numbers(book: dict) -> dict[int, int]:
    """Nummer je Tabelle im ganzen Buch, in Lesereihenfolge. Schlüssel ist id(Tabelle), denn zwei Tabellen dürfen gleich sein."""
    order = [t for topic in links.flat(book) for t in flow(topic) if isinstance(t, dict)]
    return {id(t): n for n, t in enumerate(order, 1)}


def label(table: dict, number: int) -> str:
    """„Tabelle 3: Titel“"""
    return f"{languages.say('Tabelle')} {number}" + (f": {table['caption']}" if table["caption"] else "")


def words(topic: dict) -> list[str]:
    """Aller Text eines Abschnitts in Zeilen, erst Absätze, dann Tabellen. Platzhalter fehlen."""
    return [*(p for p in paragraphs(topic["text"]) if not SPOT.fullmatch(p)), *(line for t in topic.get("tables", []) for line in lines(t))]


def plain(topic: dict, book: dict, **form) -> str:
    """Ganzer Abschnitt als Text in Lesereihenfolge, Links lesbar."""
    parts = ["\n".join(lines(x)) if isinstance(x, dict) else marks.bare(x, code=True) for x in flow(topic)]
    return links.plain("\n\n".join(parts), book, **form)


def from_markdown(text: str, start: int = 0) -> tuple[str, list[dict]]:
    """Markdown-Tabellen der KI herauslösen. An ihrer Stelle steht dann [Tabelle n], gezählt ab start + 1."""
    result, tables, rows, fence = [], [], text.split("\n"), ""
    i = 0
    while i < len(rows):
        mark = re.match(r"\s*(`{3,}|~{3,})", rows[i])
        if mark:
            fence = "" if fence and mark[1].startswith(fence) else fence or mark[1]
        if not fence and "|" in rows[i] and i + 1 < len(rows) and "|" in rows[i + 1] and _DIVIDER.fullmatch(rows[i + 1]):
            sides = [("c" if c.endswith(":") and c.startswith(":") else "r" if c.endswith(":") else "") for c in _cells(rows[i + 1])]
            body = [_cells(rows[i])]
            i += 2
            while i < len(rows) and "|" in rows[i] and len(body) < MAX_ROWS:
                body.append(_cells(rows[i]))
                i += 1
            width = min(len(body[0]), MAX_COLS)
            grid = [[_cell(c, sides[j] if j < len(sides) else "") for j, c in enumerate((r + [""] * width)[:width])] for r in body]
            tables.append(norm({"head": 1, "rows": grid}))
            result += ["", f"[Tabelle {start + len(tables)}]", ""]
            continue
        result.append(rows[i])
        i += 1
    return re.sub(r"\n{3,}", "\n\n", "\n".join(result)).strip(), tables


def _cells(row: str) -> list[str]:
    row = re.sub(r"^\s*\||(?<!\\)\|\s*$", "", row)
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row)]


def _cell(text: str, side: str) -> dict:
    cell = {"t": re.sub(r"<br\s*/?>", "\n", text)}
    for mark, key in (("**", "b"), ("`", "m")):
        inner = cell["t"][len(mark):-len(mark)]
        if len(cell["t"]) > 2 * len(mark) and cell["t"].startswith(mark) and cell["t"].endswith(mark) and mark not in inner:
            cell |= {"t": inner, key: 1}
    cell["t"] = cell["t"].replace("**", "")
    return cell | ({"a": side} if side else {})


# ---------- Export für Sphinx: Gittertabelle in reStructuredText, die einzige Form mit verbundenen Zellen für HTML und PDF ----------
def to_rst(table: dict, known: set[str], number: int) -> str:
    rows = table["rows"]
    count = len(rows[0])
    head = min(table["head"], len(rows) - 1)
    while head and any(c is None and _origin(rows, head, j)[0] < head for j, c in enumerate(rows[head])):
        head -= 1
    texts = {(i, j): _cell_rst(c, known) for i, row in enumerate(rows) for j, c in enumerate(row) if c}
    widths, heights = [3] * count, [1] * len(rows)
    for size in sorted({c.get("c", 1) for r in rows for c in r if c}):
        for (i, j), text in texts.items():
            if rows[i][j].get("c", 1) == size:
                missing = max(map(_width, text)) + 2 - (sum(widths[j:j + size]) + size - 1)
                if missing > 0:
                    widths[j + size - 1] += missing
    if table["widths"]:   # Sphinx leitet die Spaltenbreiten aus dem Gitter ab
        unit = max(w / share for w, share in zip(widths, table["widths"]))
        widths = [max(w, round(unit * share)) for w, share in zip(widths, table["widths"])]
    for (i, j), text in sorted(texts.items(), key=lambda x: rows[x[0][0]][x[0][1]].get("r", 1)):
        size = rows[i][j].get("r", 1)
        missing = len(text) - (sum(heights[i:i + size]) + size - 1)
        if missing > 0:
            heights[i + size - 1] += missing
    xs, ys = [0], [0]
    for w in widths:
        xs.append(xs[-1] + w + 1)
    for h in heights:
        ys.append(ys[-1] + h + 1)
    paper = [[" "] * (xs[-1] + 1) for _ in range(ys[-1] + 1)]
    for (i, j), text in texts.items():
        top, left = ys[i], xs[j]
        bottom, right = ys[i + rows[i][j].get("r", 1)], xs[j + rows[i][j].get("c", 1)]
        for x in range(left, right + 1):
            for y in (top, bottom):
                paper[y][x] = "+" if paper[y][x] in "+|" or x in (left, right) else "-"
        for y in range(top, bottom + 1):
            for x in (left, right):
                paper[y][x] = "+" if paper[y][x] in "+-" or y in (top, bottom) else "|"
        for n, line in enumerate(text):
            x = left + 2
            for char in line:   # breite Zeichen belegen zwei Plätze, der zweite bleibt leer
                paper[top + 1 + n][x] = char
                if _width(char) == 2:
                    paper[top + 1 + n][x + 1] = ""
                x += _width(char)
    if head:
        paper[ys[head]] = ["=" if c == "-" else c for c in paper[ys[head]]]
    caption = _rst_text(" ".join(label(table, number).split()), known)
    grid = "\n".join("   " + "".join(line).rstrip() for line in paper)
    # Der Inhalt ist vollständig maskiert und beginnt immer mit einem Gitterzeichen, kann den Block also nicht verlassen
    return f"```{{eval-rst}}\n.. table:: {caption}\n   :width: 100%\n\n{grid}\n```\n"


def _origin(rows: list, i: int, j: int) -> tuple[int, int]:
    for a in range(i, -1, -1):
        for b in range(j, -1, -1):
            c = rows[a][b]
            if c and a + c.get("r", 1) > i and b + c.get("c", 1) > j:
                return a, b
    return i, j


def _width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def _cell_rst(cell: dict, known: set[str]) -> list[str]:
    rows = [r for r in cell["t"].split("\n") if r.strip()]
    if not rows:
        return [""]
    texts = [_rst_text(" ".join(r.split()), known, "``" if cell.get("m") else "**" if cell.get("b") else "") for r in rows]
    return texts if len(texts) == 1 else [f"| {t}" for t in texts]


def _rst_text(text: str, known: set[str], mark: str = "") -> str:
    """Text für reStructuredText: jedes Satzzeichen maskiert, damit nichts davon als Befehl gilt."""
    text = "".join(c for c in unicodedata.normalize("NFC", text) if c.isprintable() and not unicodedata.combining(c))

    def safe(part: str) -> str:
        return re.sub(r"([!-/:-@\[-`{-~])", r"\\\1", part)

    def styled(part: str) -> str:
        inner = part.strip()
        if not inner or not mark:
            return safe(part)
        space = part[:len(part) - len(part.lstrip())], part[len(part.rstrip()):]
        body = f":literal:`{safe(inner)}`" if mark == "``" else f"**{safe(inner)}**"
        return f"{space[0]}\\ {body}\\ {space[1]}"

    result, last = "", 0
    for m in links.LINK.finditer(text):
        label, target = safe(m[1]), m[2]
        result += styled(text[last:m.start()])
        if target[0] != "#":
            result += f"\\ `{label} <{re.sub(r'([\\_*|])', r'\\\1', target)}>`__\\ "
        else:
            result += f"\\ :ref:`{label} <{target[1:]}>`\\ " if target[1:] in known else safe(m[1])
        last = m.end()
    return (result + styled(text[last:])).strip()

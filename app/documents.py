"""Bestehende Dokumentation aus Word (.docx), HTML oder einem ZIP mit HTML-Seiten und Bildern lesen.

read() liefert Abschnitte im Format der App: Text mit Auszeichnung (marks.py), Tabellen (tables.py) und Bilder (figures.py). Der Wortlaut bleibt,
wie er ist. Was sich nicht übernehmen lässt, steht in den Hinweisen. Dateien sind fremd: Nichts wird ausgeführt oder nachgeladen.

Zwischenschritt sind Bausteine: ("h", Ebene, Titel), ("p", Text), ("code", Text), ("table", Tabelle), ("image", Daten, Beschreibung), ("caption", Art, Titel, Text).
"""
import base64
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import unquote

import books
import figures
import links
import marks
import tables

MAX_PARTS = 5000         # Dateien in einem Archiv
MAX_SECTIONS = 1500
MAX_DEPTH = 200          # so tief dürfen Elemente verschachtelt sein
BEFORE = "Vor der ersten Überschrift"
_MONO = re.compile(r"courier|consolas|mono|menlo|lucida console", re.I)
_CAPTION = re.compile(r"(Tabelle|Table|Tab\.|Abbildung|Abb\.|Figure|Fig\.|Bild)\s*[\dA-Z]*(?:[.\-–]\d+)*\s*[:.–-]?\s*(.*)", re.I | re.S)


class DocumentError(Exception):
    """Die Datei lässt sich nicht lesen, die Meldung ist für die Oberfläche."""


def read(name: str, data: bytes, max_bytes: int) -> tuple[list[dict], list[str]]:
    """(Abschnitte, Hinweise). Ein Abschnitt ist {title, path, text, tables, images: {Platzhalter: Daten}}."""
    suffix, notes = PurePosixPath(name.lower()).suffix, []
    if suffix == ".doc":
        raise DocumentError("Das alte Word-Format .doc liest docsi nicht. Bitte in Word als .docx speichern.")
    if suffix in (".html", ".htm"):
        blocks = _Html({}, notes).blocks(_decode(data), "")
    elif suffix in (".docx", ".zip"):
        files = _unzip(data, max_bytes)
        if "word/document.xml" in files:
            blocks = _lists(_Word(files, notes).blocks())
        else:
            pages = sorted((n for n in files if n.lower().endswith((".html", ".htm"))), key=lambda n: (PurePosixPath(n).stem.lower() not in ("index", "start"), n))
            if not pages:
                raise DocumentError("Darin ist weder ein Word-Dokument noch eine HTML-Seite.")
            blocks = [b for page in pages for b in _Html(files, notes).blocks(_decode(files[page]), page)]
    else:
        raise DocumentError("Möglich sind Word (.docx), HTML und ein ZIP mit HTML-Seiten und Bildern.")
    found = _sections(_captions(blocks), notes)
    if not found:
        raise DocumentError("In der Datei steht kein Text, den docsi lesen kann.")
    if len(found) > MAX_SECTIONS:
        raise DocumentError(f"Die Datei hat mehr als {MAX_SECTIONS} Abschnitte. Bitte aufteilen.")
    return found, list(dict.fromkeys(notes))


def _unzip(data: bytes, max_bytes: int) -> dict[str, bytes]:
    try:
        archive, files, total = zipfile.ZipFile(io.BytesIO(data)), {}, 0
        entries = [i for i in archive.infolist() if not i.is_dir()]
        if len(entries) > MAX_PARTS:
            raise DocumentError("Das Archiv hat zu viele Dateien.")
        for info in entries:
            with archive.open(info) as entry:
                content = entry.read(max_bytes - total + 1)   # Größenangabe im ZIP kann falsch sein
            total += len(content)
            if total > max_bytes:
                raise DocumentError("Die Datei ist entpackt zu groß.")
            files[info.filename.replace("\\", "/")] = content
        return files
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, EOFError):
        raise DocumentError("Die Datei ist beschädigt oder mit einem Passwort geschützt.") from None


def _decode(data: bytes) -> str:
    named = re.search(rb"charset\s*=\s*[\"']?([\w-]+)", data[:4000], re.I)
    for code in ("utf-8-sig", named[1].decode() if named else "", "cp1252"):
        try:
            return data.decode(code)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "latin-1", errors="replace")


# ---------- Text mit Auszeichnung ----------
def _same(text: str) -> str:
    return "".join(p["t"] for p in marks.pieces(text))


def _plain(text: str) -> str:
    """Gewöhnlicher Text: Zeichen, die sonst etwas auszeichnen würden, bekommen ein \\ davor, aber nur, wenn es nötig ist."""
    found = marks.pieces(text)
    return text if len(found) <= 1 and all(p == {"t": text} for p in found) else re.sub(r"([*~`\[\]])", r"\\\1", text)


def _marked(run: dict) -> str:
    """Ein Stück {t, b, i, u, s, m, to} als ausgezeichneter Text. Leerzeichen am Rand bleiben außerhalb."""
    lines = []
    for line in run["t"].split("\n"):
        core = line.strip()
        if not core:
            lines.append(line)
            continue
        if run.get("m") and "`" not in core:
            out = f"`{core}`"
        elif run.get("to") and links.LINK.fullmatch(f"[{core}]({run['to']})"):
            out = f"[{core}]({run['to']})"
        else:
            out = _plain(core)
        star = "*" * (2 * bool(run.get("b")) + bool(run.get("i")))
        out = f"~~{out}~~" if run.get("s") else out
        out = f"{star}{out}{star}"
        out = f"[{out}]{{u}}" if run.get("u") and not run.get("to") else out
        lines.append(line[:len(line) - len(line.lstrip())] + out + line[len(line.rstrip()):])
    return "\n".join(lines)


def _text(runs: list[dict]) -> str:
    """Stücke eines Absatzes zusammensetzen. Ginge dabei ein Zeichen verloren, zählt der Wortlaut mehr als die Auszeichnung."""
    joined: list[dict] = []
    for run in runs:
        look = {k: v for k, v in run.items() if k != "t" and v}
        if joined and ({k: v for k, v in joined[-1].items() if k != "t"} == look or not run["t"].strip()):
            joined[-1]["t"] += run["t"]
        elif run["t"]:
            joined.append({"t": run["t"], **look})
    whole = re.sub(r"[ \t\xa0]+", " ", "".join(r["t"] for r in joined))
    text = re.sub(r"[ \t\xa0]+", " ", "".join(map(_marked, joined)))
    if _same(text) != whole:
        text = _plain(whole)
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return "\n".join("\\" + line if marks.START.match(line) else line for line in lines)


def _bare(runs: list[dict]) -> str:
    return re.sub(r"[ \t\xa0]+", " ", "".join(r["t"] for r in runs)).strip()


def _code(text: str) -> str:
    fence = "`" * max(3, *(len(m) + 1 for m in re.findall(r"`+", text)), 3)
    return f"{fence}\n{text.strip(chr(10))}\n{fence}"


def _cell(blocks: list[tuple], spare: list[tuple]) -> dict:
    """Inhalt einer Zelle. Bilder passen nicht hinein und kommen hinter die Tabelle (spare)."""
    parts, bold = [], []
    for b in blocks:
        if b[0] == "image":
            spare.append(b)
        elif b[0] == "table":
            parts += [" | ".join(c["t"] for c in row if c) for row in b[1]["rows"]]
        elif b[0] in ("p", "code", "caption", "h"):
            raw = b[1] if b[0] in ("p", "code") else b[-1]
            found = marks.pieces(raw) if b[0] == "p" else [{"t": raw}]
            bold.append(b[0] == "h" or all(p.get("b") for p in found if p["t"].strip()))
            parts.append("".join(p.get("raw") or p["t"] for p in found) if b[0] == "p" else raw)
    return {"t": "\n".join(p.lstrip("\\") for p in parts if p.strip()), **({"b": 1} if bold and all(bold) else {})}


def _table(rows: list[list[dict | None]], head: int, caption: str, notes: list[str]) -> list[tuple]:
    rows = [r for r in rows if r]
    if not rows:
        return []
    if len(rows) == 1 and len(rows[0]) == 1:   # ein Kasten, keine Tabelle
        return [("p", line) for line in (rows[0][0] or {"t": ""})["t"].split("\n") if line.strip()]
    if head:
        for cell in filter(None, (c for r in rows[:head] for c in r)):
            cell.pop("b", None)   # der Kopf ist ohnehin fett
    try:
        return [("table", tables.norm({"rows": rows, "head": min(head, len(rows) - 1), "caption": caption, "wide": len(rows[0]) > 7}))]
    except tables.TableError as exc:
        notes.append(f"Eine Tabelle fehlt, weil sie zu groß ist. {exc}")
        return [("p", "Hier fehlt eine Tabelle, die für docsi zu groß ist.")]


# ---------- Abschnitte ----------
def _captions(blocks: list[tuple]) -> list[tuple]:
    """Beschriftungen gehören zur Tabelle oder zum Bild daneben. Steht nichts daneben, bleiben sie Text."""
    out = list(blocks)
    for i, b in enumerate(out):
        if b[0] != "caption":
            continue
        kind = b[1]
        near = (i - 1, i + 1) if kind == "image" else (i + 1, i - 1)
        for j in near:
            if 0 <= j < len(out) and out[j][0] == kind and not (out[j][1]["caption"] if kind == "table" else len(out[j]) > 3):
                out[j] = ("table", {**out[j][1], "caption": b[2][:300]}) if kind == "table" else (*out[j][:3], b[2])
                out[i] = ("none",)
                break
        else:
            out[i] = ("p", _plain(b[3]))
    return [b for b in out if b[0] != "none"]


def _named(text: str) -> tuple | None:
    """Beschriftung wie „Tabelle 3: Titel“ als Baustein."""
    found = _CAPTION.fullmatch(text.strip())
    return found and ("caption", "table" if found[1].lower().startswith("tab") else "image", found[2].strip(), text.strip())


def _sections(blocks: list[tuple], notes: list[str]) -> list[dict]:
    found, path = [], []
    now = {"title": BEFORE, "path": [], "parts": [], "tables": [], "images": {}}
    for b in [*blocks, ("h", 1, "")]:
        if b[0] == "h":
            if now["parts"]:
                found.append({**{k: now[k] for k in ("title", "path", "tables", "images")}, "text": "\n\n".join(now["parts"])})
            path = [(n, t) for n, t in path if n < b[1]]
            now = {"title": b[2][:200], "path": [t for _, t in path], "parts": [], "tables": [], "images": {}}
            path.append((b[1], b[2][:200]))
        elif b[0] == "table":
            now["tables"].append(b[1])
            now["parts"].append(f"[Tabelle {len(now['tables'])}]")
        elif b[0] == "image":
            data = b[1]
            if books.image_type(data) == figures.SVG:
                data = figures.clean_svg(data)
            if not data or not books.image_type(data) or len(data) > books.MAX_IMAGE:
                notes.append(f"Ein Bild in „{now['title']}“ fehlt: Möglich sind PNG, JPG, WebP und SVG bis {books.MAX_IMAGE // 1024 // 1024} MB.")
                continue
            key, one = f"@{len(now['images']) + 1}", lambda s: re.sub(r"\s+", " ", s).replace("`", "'").strip()[:300]
            now["images"][key] = data
            now["parts"].append(f"```bild\ndatei: {key}\ntitel: {one(b[3] if len(b) > 3 else '')}\nbeschreibung: {one(b[2])}\n```")
        elif b[1].strip():
            now["parts"].append(_code(b[1]) if b[0] == "code" else b[1])
    return found


# ---------- Word ----------
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _xml(data: bytes | None):
    if not data:
        return None
    if re.search(rb"<!DOCTYPE|<!ENTITY", data[:2000], re.I) or b"<!ENTITY" in data:
        raise DocumentError("Die Datei enthält XML, das docsi aus Sicherheitsgründen nicht liest.")
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        raise DocumentError("Die Word-Datei ist beschädigt.") from None


def _local(el) -> str:
    return el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""


class _Word:
    def __init__(self, files: dict[str, bytes], notes: list[str]):
        self.files, self.notes, self.count = files, notes, {}
        self.body = _xml(files["word/document.xml"]).find(f"{_W}body")
        rels = _xml(files.get("word/_rels/document.xml.rels"))
        self.rels = {r.get("Id"): (r.get("Target", ""), r.get("TargetMode") == "External") for r in rels} if rels is not None else {}
        self.styles, self.kinds = {}, {}
        styles = _xml(files.get("word/styles.xml"))
        for s in styles.iter(f"{_W}style") if styles is not None else ():
            level, based = s.find(f"{_W}pPr/{_W}outlineLvl"), s.find(f"{_W}basedOn")
            name = s.find(f"{_W}name")
            self.styles[s.get(f"{_W}styleId")] = {"name": (name.get(f"{_W}val") if name is not None else "").lower(), "level": int(level.get(f"{_W}val")) if level is not None else None,
                                                  "based": based.get(f"{_W}val") if based is not None else None, "num": s.find(f"{_W}pPr/{_W}numPr"), "run": s.find(f"{_W}rPr")}
        numbers = _xml(files.get("word/numbering.xml"))
        if numbers is not None:
            plain = {a.get(f"{_W}abstractNumId"): {lv.get(f"{_W}ilvl"): self._val(lv, "numFmt") for lv in a.iter(f"{_W}lvl")} for a in numbers.iter(f"{_W}abstractNum")}
            self.kinds = {n.get(f"{_W}numId"): plain.get(self._val(n, "abstractNumId"), {}) for n in numbers.iter(f"{_W}num")}
        self.feet = {}
        for part, tag in (("footnotes", "footnote"), ("endnotes", "endnote")):
            root = _xml(files.get(f"word/{part}.xml"))
            for f in root.iter(f"{_W}{tag}") if root is not None else ():
                self.feet[tag, f.get(f"{_W}id")] = " ".join("".join(t.text or "" for t in p.iter(f"{_W}t")) for p in f.iter(f"{_W}p")).strip()
        self.used: list[str] = []
        self.shown = 0

    @staticmethod
    def _val(el, name: str) -> str | None:
        found = el.find(f"{_W}{name}") if el is not None else None
        return found.get(f"{_W}val", "true") if found is not None else None

    def _style(self, style_id: str | None, key: str):
        for _ in range(12):
            style = self.styles.get(style_id)
            if not style:
                return None
            if style[key] is not None:
                return style[key]
            style_id = style["based"]
        return None

    def blocks(self) -> list[tuple]:
        if self.body is None:
            raise DocumentError("Die Word-Datei ist beschädigt.")
        out: list[tuple] = []
        for b in self._walk(self.body, 0):
            if b[0] == "h" and self.used:   # Fußnoten stehen am Ende ihres Abschnitts
                out += self._feet()
            if b[0] == "code" and out and out[-1][0] == "code":
                out[-1] = ("code", out[-1][1] + "\n" + b[1])
            else:
                out.append(b)
        out += self._feet()
        if self.shown:
            self.notes.append("Fußnoten stehen am Ende ihres Abschnitts, denn docsi hat keine Fußnoten.")
        for name, text in (("m:oMath", "Formeln kommen nur als einfacher Text mit. Bitte prüfen."), ("w:comment", "Kommentare aus Word kommen nicht mit."),
                           ("w:del", "Nicht angenommene Löschungen aus der Änderungsverfolgung fehlen, Einfügungen sind übernommen."), ("chart", "Diagramme, SmartArt und eingebettete Objekte aus Word fehlen. Fügen Sie sie als Bild ein.")):
            if self.count.get(name):
                self.notes.append(text)
        self.notes.append("Kopf- und Fußzeilen und das Inhaltsverzeichnis kommen nicht mit. Verweise wie „siehe Abschnitt 3.2“ sind gewöhnlicher Text und nennen noch die alten Nummern.")
        return out

    def _feet(self) -> list[tuple]:
        out, self.used = [("p", _plain(t)) for t in self.used], []
        return out

    def _walk(self, parent, depth: int):
        if depth > MAX_DEPTH:
            raise DocumentError("Die Datei ist zu tief verschachtelt.")
        for el in parent:
            tag = _local(el)
            if tag == "p":
                yield from self._paragraph(el, depth)
            elif tag == "tbl":
                yield from self._grid(el, depth)
            elif tag == "sdt":
                gallery = el.find(f".//{_W}docPartGallery")
                if gallery is None or "table of contents" not in gallery.get(f"{_W}val", "").lower():
                    yield from self._walk(el.find(f"{_W}sdtContent") if el.find(f"{_W}sdtContent") is not None else [], depth + 1)
            elif tag in ("customXml", "ins", "moveTo"):
                yield from self._walk(el, depth + 1)

    def _paragraph(self, p, depth: int):
        props = p.find(f"{_W}pPr")
        style = self._val(props, "pStyle")
        name = self._style(style, "name") or ""
        if re.match(r"(toc|verzeichnis|table of figures|abbildungsverzeichnis)\b", name):
            return
        runs, spare = [], []
        self._runs(p, {}, runs, spare, self._style(style, "run"), depth)
        bare, own = _bare(runs), self._val(props, "outlineLvl")
        level = int(own) if own else self._style(style, "level")
        if level is None and (m := re.match(r"(?:heading|überschrift) (\d)", name)):
            level = int(m[1]) - 1
        if level is not None and level < 9 and bare:
            yield ("h", level + 1, bare)
        elif re.match(r"(caption|beschriftung)", name) and (named := _named(bare)):
            yield named
        elif bare and all(r.get("m") for r in runs if r["t"].strip()):
            yield ("code", "".join(r["t"] for r in runs))
        elif bare:
            text, listed = _text(runs), props.find(f"{_W}numPr") if props is not None else None
            listed = listed if listed is not None else self._style(style, "num")
            number, depth_in = self._val(listed, "numId"), self._val(listed, "ilvl") or "0"
            if listed is not None and number != "0":
                kind = self.kinds.get(number, {}).get(depth_in) or "bullet"
                yield ("li", "bullet" if kind in ("bullet", "none") else "number", int(depth_in), number, text.replace("\n", " "))
            else:
                yield ("p", text)
        yield from spare

    def _runs(self, parent, look: dict, runs: list[dict], spare: list[tuple], base, depth: int) -> None:
        if depth > MAX_DEPTH:
            raise DocumentError("Die Datei ist zu tief verschachtelt.")
        for el in parent:
            tag = _local(el)
            if tag == "r":
                mine = {**look, **self._look(base), **self._look(el.find(f"{_W}rPr"))}
                for part in el:
                    kind = _local(part)
                    if kind == "t":
                        runs.append({"t": part.text or "", **mine})
                    elif kind in ("tab", "noBreakHyphen"):
                        runs.append({"t": " " if kind == "tab" else "-", **mine})
                    elif kind in ("br", "cr") and part.get(f"{_W}type") not in ("page", "column"):
                        runs.append({"t": "\n", **mine})
                    elif kind in ("footnoteReference", "endnoteReference") and (note := self.feet.get((kind[:-9], part.get(f"{_W}id")))):
                        self.shown += 1
                        runs.append({"t": f" (Fußnote {self.shown})"})
                        self.used.append(f"Fußnote {self.shown}: {note}")
                    elif kind in ("drawing", "pict", "object", "AlternateContent"):
                        self._drawing(part, spare, depth)
                    elif kind == "commentReference":
                        self.count["w:comment"] = 1
            elif tag == "hyperlink":
                to, outside = self.rels.get(el.get(f"{_R}id"), ("", False))
                self._runs(el, {**look, **({"to": to} if outside and re.match(r"(https?://|mailto:)", to) else {})}, runs, spare, base, depth + 1)
            elif tag in ("del", "moveFrom"):
                self.count["w:del"] = 1
            elif tag in ("oMath", "oMathPara"):
                self.count["m:oMath"] = 1
                runs.append({"t": "".join(t.text or "" for t in el.iter() if _local(t) == "t"), "m": 1})
            elif tag == "sdt":
                self._runs(el.find(f"{_W}sdtContent") if el.find(f"{_W}sdtContent") is not None else [], look, runs, spare, base, depth + 1)
            elif tag in ("ins", "moveTo", "smartTag", "fldSimple", "customXml", "dir", "bdo"):
                self._runs(el, look, runs, spare, base, depth + 1)

    def _look(self, props) -> dict:
        if props is None:
            return {}
        out = {}
        for key, name in (("b", "b"), ("i", "i"), ("s", "strike"), ("u", "u")):
            if (value := self._val(props, name)) is not None:
                out[key] = value not in ("0", "false", "none")
        if (font := props.find(f"{_W}rFonts")) is not None:
            out["m"] = bool(_MONO.search(font.get(f"{_W}ascii", "")))
        return out

    def _drawing(self, el, spare: list[tuple], depth: int) -> None:
        if _local(el) == "AlternateContent":   # dieselbe Zeichnung doppelt, für neue und alte Versionen
            el = next((x for x in el if _local(x) == "Choice"), None)
            if el is None:
                return
        seen = [x for x in el.iter()]
        about = next((x.get("descr") or x.get("title") or "" for x in seen if _local(x) == "docPr"), "")
        found = False
        for x in seen:
            source = x.get(f"{_R}embed") if _local(x) == "blip" else x.get(f"{_R}id") if _local(x) == "imagedata" else None
            if source and (target := self.rels.get(source)) and not target[1]:
                path = target[0].lstrip("/") if target[0].startswith("/") else f"word/{target[0]}"
                spare.append(("image", self.files.get(path, b""), about))
                found = True
        boxes = [x for x in seen if _local(x) == "txbxContent"]
        for box in boxes:
            spare += list(self._walk(box, depth + 1))
        if not found and not boxes:
            self.count["chart"] = 1

    def _grid(self, tbl, depth: int) -> list[tuple]:
        rows, spare, head, above = [], [], 0, {}   # above: Spalte -> Zelle, die nach unten weiterläuft
        for tr in (x for x in tbl if _local(x) == "tr"):
            row: list[dict | None] = []
            if self._val(tr.find(f"{_W}trPr"), "tblHeader") not in (None, "0", "false") and head == len(rows):
                head += 1
            for tc in (x for x in tr if _local(x) == "tc"):
                props, at = tc.find(f"{_W}tcPr"), len(row)
                wide = max(1, min(int(self._val(props, "gridSpan") or 1), tables.MAX_COLS))
                merge = props.find(f"{_W}vMerge") if props is not None else None
                if merge is not None and merge.get(f"{_W}val") != "restart" and at in above:
                    above[at]["r"] = above[at].get("r", 1) + 1
                    row += [None] * wide
                    continue
                cell = _cell(_lists(list(self._walk(tc, depth + 1))), spare) | ({"c": wide} if wide > 1 else {})
                above.pop(at, None)
                if merge is not None:
                    above[at] = cell
                row += [cell, *[None] * (wide - 1)]
            rows.append(row)
        return _table(rows, head or int(len(rows) > 1), "", self.notes) + spare


def _lists(blocks: list[tuple]) -> list[tuple]:
    """Aufeinanderfolgende Listenpunkte ("li", Art, Ebene, Liste, Text) zu einem Absatz machen."""
    out, items, count, top = [], [], {}, None
    for b in [*blocks, ("end",)]:
        if b[0] == "li":
            _, kind, level, key, text = b
            if level == 0 and key != top:   # hier beginnt eine andere Liste
                if items:
                    out.append(("p", "\n".join(items)))
                items, count, top = [], {}, key
            for deeper in [k for k in count if k > level]:
                del count[deeper]
            count[level] = count.get(level, 0) + 1
            items.append("  " * level + (f"{count[level]}. " if kind == "number" else "- ") + (text[1:] if text.startswith("\\") else text))
            continue
        if items:
            out.append(("p", "\n".join(items)))
            items = []
        if b[0] == "h":
            count, top = {}, None
        if b[0] != "end":
            out.append(b)
    return out


# ---------- HTML ----------
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_SKIP = {"title", "script", "style", "noscript", "template", "nav", "head", "svg", "iframe", "object", "button", "select", "form", "footer", "audio", "video", "canvas"}
_BLOCKS = {"p", "div", "section", "article", "main", "body", "html", "header", "aside", "ul", "ol", "li", "table", "pre", "figure", "blockquote", "dl", "dt", "dd", "address", "details", "summary", "center",
           "h1", "h2", "h3", "h4", "h5", "h6", "hr", "caption", "figcaption"}
_LOOKS = {"b": "b", "strong": "b", "i": "i", "em": "i", "cite": "i", "u": "u", "s": "s", "del": "s", "strike": "s", "code": "m", "kbd": "m", "samp": "m", "tt": "m"}
_CLOSES = {"li": {"li"}, "tr": {"tr", "td", "th"}, "td": {"td", "th"}, "th": {"td", "th"}, "dt": {"dt", "dd"}, "dd": {"dt", "dd"}, "p": {"p"}}   # Ende-Tags, die HTML weglassen darf


class _Tree(HTMLParser):
    """Einfacher Baum: Element = [Name, Attribute, Kinder], Text = str."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = ["root", {}, []]
        self.open = [self.root]

    def handle_starttag(self, tag, attrs):
        tag = tag.rsplit(":", 1)[-1]
        stop = {"ul", "ol", "table", "dl", "td", "th"} - {tag}
        closes = _CLOSES.get(tag, set()) | ({"p"} if tag in _BLOCKS else set())
        for i in range(len(self.open) - 1, 0, -1):
            if self.open[i][0] in closes:
                del self.open[i:]
                if tag not in ("tr",):
                    break
            elif self.open[i][0] in stop:
                break
        el = [tag, dict(attrs), []]
        self.open[-1][2].append(el)
        if tag not in _VOID:
            if len(self.open) > MAX_DEPTH:
                raise DocumentError("Die Datei ist zu tief verschachtelt.")
            self.open.append(el)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID and self.open[-1][0] == tag:
            self.open.pop()

    def handle_endtag(self, tag):
        for i in range(len(self.open) - 1, 0, -1):
            if self.open[i][0] == tag:
                del self.open[i:]
                return

    def handle_data(self, data):
        self.open[-1][2].append(data)


def _find(el, name: str):
    todo = [el]
    while todo:
        x = todo.pop(0)
        if x[0] == name:
            return x
        todo += [k for k in x[2] if isinstance(k, list)]
    return None


def _raw(el) -> str:
    return "".join(k if isinstance(k, str) else "\n" if k[0] == "br" else _raw(k) for k in el[2])


class _Html:
    def __init__(self, files: dict[str, bytes], notes: list[str]):
        self.files, self.notes, self.page = files, notes, ""

    def blocks(self, text: str, page: str) -> list[tuple]:
        tree = _Tree()
        tree.feed(text)
        tree.close()
        self.page, out = page, []
        self._flow(_find(tree.root, "main") or _find(tree.root, "body") or tree.root, out, 0, "")
        found, title = _lists(out), _find(tree.root, "title")
        if page and not any(b[0] == "h" for b in found[:1]):   # mehrere Seiten: Jede beginnt mit ihrem Titel
            found.insert(0, ("h", 1, (_raw(title).strip() if title else "") or PurePosixPath(page).stem))
        return found

    def _flow(self, el, out: list[tuple], level: int, key: str, look: dict | None = None) -> None:
        """Blöcke eines Elements. Text zwischen Blöcken wird ein eigener Absatz."""
        runs: list[dict] = []

        def flush() -> None:
            bare = _bare(runs)
            if re.match(r"(Tabelle|Table|Abbildung|Abb\.|Figure) \d+[\d.\-]*\s*[:.] ", bare) and len(bare) < 200 and (named := _named(bare)):   # Word speichert Beschriftungen in HTML als Absatz
                out.append(named)
            elif bare:
                out.append(("p", _text(runs)))
            runs.clear()

        def inline(kid, look: dict) -> None:
            if isinstance(kid, str):
                runs.append({"t": re.sub(r"\s+", " ", kid), **look})
                return
            tag, attrs = kid[0], kid[1]
            if tag in _SKIP or "hidden" in attrs or re.search(r"display\s*:\s*none", attrs.get("style") or "", re.I):
                return
            if tag == "br":
                runs.append({"t": "\n"})
            elif tag == "img":
                flush()
                self._image(attrs, out)
            elif tag in _BLOCKS:
                flush()
                self._block(kid, out, level, key, look)
            else:
                more = {_LOOKS[tag]: 1} if tag in _LOOKS else {}
                style = attrs.get("style") or ""
                if re.search(r"font-weight\s*:\s*(bold|[6-9]00)", style, re.I):
                    more["b"] = 1
                if tag == "a" and re.match(r"(https?://|mailto:)", attrs.get("href") or "", re.I):
                    more["to"] = attrs["href"].strip()
                for k in kid[2]:
                    inline(k, {**look, **more})
        for kid in el[2]:
            inline(kid, look or {})
        flush()

    def _block(self, el, out: list[tuple], level: int, key: str, look: dict) -> None:
        tag, kids = el[0], el[2]
        if re.fullmatch(r"h[1-6]", tag):
            inner: list[tuple] = []
            self._flow(el, inner, 0, "")
            out += [("h", int(tag[1]), re.sub(r"\s+", " ", "".join(p["t"] for b in inner if b[0] == "p" for p in marks.pieces(b[1]))).rstrip("¶#").strip())] if any(b[0] == "p" for b in inner) else []
            out += [b for b in inner if b[0] != "p"]
        elif tag == "pre":
            out.append(("code", _raw(el)))
        elif tag == "table":
            self._grid(el, out)
        elif tag in ("ul", "ol"):
            for item in (k for k in kids if isinstance(k, list)):
                if item[0] in ("ul", "ol"):   # falsch verschachtelt, kommt oft vor
                    self._block(item, out, level + 1, key, look)
                    continue
                inner: list[tuple] = []
                self._flow(item, inner, level + 1, f"{key}/{id(item)}", look)
                first = True
                for b in inner:
                    if b[0] == "p" and first:
                        out.append(("li", "number" if tag == "ol" else "bullet", level, f"{key}/{id(el)}", b[1].replace("\n", " ")))
                    elif b[0] == "p" and out and out[-1][0] == "li":
                        out[-1] = (*out[-1][:4], f"{out[-1][4]} {b[1]}".replace("\n", " "))
                    else:
                        out.append(b)
                    first = False
        elif tag in ("figcaption", "caption"):
            text = re.sub(r"\s+", " ", _raw(el)).strip()
            if text:
                named = _named(text)
                out.append(("caption", "image" if tag == "figcaption" else "table", named[2] if named else text, text))
        elif tag == "dt":
            self._flow(el, out, level, key, {**look, "b": 1})
        elif tag != "hr":
            self._flow(el, out, level, key, look)

    def _grid(self, el, out: list[tuple]) -> None:
        rows, spare, head, caption, todo = [], [], 0, "", [(k, False) for k in el[2] if isinstance(k, list)]
        taken: dict[tuple[int, int], bool] = {}
        while todo:
            kid, top = todo.pop(0)
            if kid[0] in ("thead", "tbody", "tfoot"):
                todo = [(k, kid[0] == "thead") for k in kid[2] if isinstance(k, list)] + todo
            elif kid[0] == "caption":
                text = re.sub(r"\s+", " ", _raw(kid)).strip()
                caption = (named[2] if (named := _named(text)) else text)
            elif kid[0] == "tr":
                cells, row, at = [k for k in kid[2] if isinstance(k, list) and k[0] in ("td", "th")], [], 0
                for cell in cells:
                    while taken.get((len(rows), at)):
                        row.append(None)
                        at += 1
                    span = [max(1, min(int(m[0]), top_)) if (m := re.match(r"\d+", cell[1].get(k) or "")) else 1 for k, top_ in (("colspan", tables.MAX_COLS), ("rowspan", tables.MAX_ROWS))]
                    if at + span[0] > tables.MAX_COLS:
                        break
                    inner: list[tuple] = []
                    self._flow(cell, inner, 0, "")
                    row += [_cell(_lists(inner), spare) | ({"c": span[0]} if span[0] > 1 else {}) | ({"r": span[1]} if span[1] > 1 else {}), *[None] * (span[0] - 1)]
                    for down in range(1, span[1]):
                        for right in range(span[0]):
                            taken[len(rows) + down, at + right] = True
                    at += span[0]
                if (top or cells and all(c[0] == "th" for c in cells)) and head == len(rows):
                    head += 1
                if row:
                    rows.append(row)
        out += _table(rows, head, caption, self.notes) + spare

    def _image(self, attrs: dict, out: list[tuple]) -> None:
        source, about = attrs.get("src") or "", attrs.get("alt") or attrs.get("title") or ""
        if m := re.match(r"data:image/[\w.+-]+;base64,(.*)", source, re.S | re.I):
            try:
                out.append(("image", base64.b64decode(re.sub(r"\s", "", m[1])), about))
            except ValueError:
                self.notes.append("Ein eingebettetes Bild ist beschädigt und fehlt.")
            return
        parts: list[str] = []
        for part in [*PurePosixPath(self.page).parent.parts, *unquote(source.split("?")[0]).split("/")]:
            if part == "..":
                parts = parts[:-1]
            elif part not in ("", "."):
                parts.append(part)
        if data := self.files.get("/".join(parts)):
            out.append(("image", data, about))
        elif source:
            self.notes.append(f"Das Bild {source[:120]} liegt nicht in der Datei und fehlt. Laden Sie die Seite mit ihren Bildern als ZIP hoch.")

"""Bilder im Text. Ein Bild steht als Block im Text, die Datei liegt in der Datenbank (books.add_image):

```bild
datei: <id>
titel: Aufbau
beschreibung: Was zu sehen ist
```

Dasselbe Format liest die Oberfläche (static/js/diagrams.js). Diagramme in ```mermaid zählen bei den Nummern mit.
"""
import re
import xml.etree.ElementTree as ET

import links

_BLOCK = re.compile(r"^[ \t]*(`{3,}|~{3,})[ \t]*(bild|mermaid)[ \t]*\n(.*?)^[ \t]*\1[`~]*[ \t]*$", re.S | re.M | re.I)
_LINE = re.compile(r"^[ \t]*(datei|titel|beschreibung):[ \t]*(.*?)[ \t]*$", re.M | re.I)
_TITLE = re.compile(r"^[ \t]*accTitle\s*:[ \t]*(.*)$", re.M)   # Titel eines Diagramms
_ID = re.compile(r"[0-9a-f]{32}")
SVG = "image/svg+xml"
SUFFIX = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", SVG: "svg"}


def _parse(source: str) -> dict:
    found = {k.lower(): v for k, v in _LINE.findall(source)}
    return {"file": found.get("datei", ""), "title": found.get("titel", ""), "descr": found.get("beschreibung", "")}


def replace(text: str, make) -> str:
    """Jeden Bildblock durch make({file, title, descr}, Quelltext) ersetzen. Diagramme bleiben stehen."""
    return _BLOCK.sub(lambda m: make(_parse(m[3]), m[3].rstrip("\n")) if m[2].lower() == "bild" else m[0], text)


def readable(text: str) -> str:
    """Für den Vergleich: Titel und Beschreibung statt der Kennung."""
    return replace(text, lambda f, _: "\n".join(x for x in (f"Bild: {f['title']}", f["descr"]) if x))


def files(book: dict) -> set[str]:
    """ids aller Bilder in einem Buch."""
    found = set()
    for topic in links.flat(book):
        replace(topic["text"], lambda f, _: found.add(f["file"]) or "")
    return {f for f in found if _ID.fullmatch(f)}


def numbers(book: dict) -> dict[str, int]:
    """Nummer je Abbildung, Schlüssel ist der Quelltext im Block. Gleiches behält die erste Nummer, wie in der Oberfläche."""
    order = [m[3].rstrip("\n") for t in links.flat(book) for m in _BLOCK.finditer(t["text"])]
    return {source: order.index(source) + 1 for source in order}


def titles(text: str) -> list[tuple[str, str]]:
    """(Quelltext, Titel) jeder Abbildung im Text."""
    found = [(m[2].lower(), m[3].rstrip("\n")) for m in _BLOCK.finditer(text)]
    return [(source, _parse(source)["title"] if kind == "bild" else (title[1].strip() if (title := _TITLE.search(source)) else "")) for kind, source in found]


def is_svg(data: bytes) -> bool:
    return bool(re.match(rb"(?:\xef\xbb\xbf)?\s*(?:<\?xml[^>]*\?>\s*|<!--.*?-->\s*|<!DOCTYPE[^>\[]*>\s*)*<svg[\s>]", data[:20000], re.S))


def clean_svg(data: bytes) -> bytes | None:
    """SVG ohne Skripte, Ereignisse und Verweise nach außen. None: nicht lesbar. Gezeigt wird es außerdem nur als Bild, nie als Seite."""
    if re.search(rb"<!ENTITY|<!DOCTYPE[^>]*\[", data, re.I):
        return None   # eigene Entitäten könnten sich beim Lesen aufblähen
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError, LookupError):
        return None
    if root.tag != "{http://www.w3.org/2000/svg}svg":   # ohne diese Angabe zeigt es kein Browser als Bild
        return None
    todo = [root]
    while todo:
        el = todo.pop()
        for child in list(el):
            if not isinstance(child.tag, str) or _name(child.tag) in _BAD:
                _drop(el, child)
            else:
                todo.append(child)
        for key, value in list(el.attrib.items()):
            name = _name(key)
            if name.startswith("on") or (name in ("href", "src") and not re.match(r"\s*(#|data:image/)", value, re.I)) or _outside(value) and name != "content":
                del el.attrib[key]
        if _name(el.tag) == "style" and el.text:
            text = re.sub(r"@import[^;]*;?", "", el.text)
            el.text = re.sub(r"url\([^)]*\)", "none", text) if _outside(text) else text
    for prefix, uri in (("", "http://www.w3.org/2000/svg"), ("xlink", "http://www.w3.org/1999/xlink"), ("xhtml", "http://www.w3.org/1999/xhtml")):
        ET.register_namespace(prefix, uri)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


_BAD = {"script", "iframe", "object", "embed", "handler", "listener", "link", "meta", "base", "form", "audio", "video"}


def _name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _outside(value: str) -> bool:
    """Lädt der Wert etwas über url(…)?"""
    return any(not re.match(r"#|data:(image|font)/", x, re.I) for x in re.findall(r"url\(\s*['\"]?\s*([^'\")\s]*)", value, re.I)) or "javascript:" in value.lower()


def _drop(parent, child) -> None:
    """Entfernen, ohne den Text dahinter zu verlieren."""
    at = list(parent).index(child)
    if child.tail:
        if at:
            parent[at - 1].tail = (parent[at - 1].tail or "") + child.tail
        else:
            parent.text = (parent.text or "") + child.tail
    parent.remove(child)

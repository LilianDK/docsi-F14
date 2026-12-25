"""Abkürzungsverzeichnis: Einträge der Wortliste mit Kurzform, je Buch nur die, die darin vorkommen.

Was als Vorkommen zählt, gilt auch in der Oberfläche (static/js/abbreviations.js).
"""
import re

import figures
import links
import marks
import tables


def _visible(book: dict) -> str:
    """Was man im Buch liest, ohne Codeblöcke, Diagrammquelltext und Linkziele."""
    rows = []
    for topic in links.flat(book):
        rows += [topic["title"], *tables.words({**topic, "text": figures.readable(topic["text"])})]
    text = "\n\n".join(r for r in rows if not re.match(r"\s*(`{3}|~{3})", r))
    return links.LINK.sub(lambda m: m[1], marks.bare(text))


def of_book(book: dict, terms: list[dict]) -> list[dict]:
    """[{short, long, note}] nach Kurzform sortiert. Ohne ausgeschriebene Form steht nichts im Verzeichnis."""
    known = {t["short"]: t for t in reversed(terms) if t["short"] and t["word"]}
    if not known:
        return []
    names = "|".join(re.escape(s) for s in sorted(known, key=len, reverse=True))
    used = set(re.findall(rf"(?<!\w)({names})s?(?!\w)", _visible(book)))
    return [{"short": s, "long": known[s]["word"], "note": known[s]["note"]} for s in sorted(used, key=lambda s: (s.lower(), s))]

"""Änderungen eines Release gegenüber dem vorherigen Release desselben Buchs.

Verglichen wird über die feste id jedes Abschnitts. Umbenannte oder neu nummerierte Abschnitte gelten deshalb nicht als
entfallen und neu.
"""
import re
from difflib import SequenceMatcher

import figures
import links
import marks
import tables

KINDS = {"neu": "Neu", "geaendert": "Geändert", "umbenannt": "Umbenannt", "verschoben": "Verschoben",
         "nummer": "Nur neue Nummer", "entfallen": "Entfallen"}
_TOKEN = re.compile(links.LINK.pattern.replace("(", "(?:").replace("(?:?:", "(?:") + r"|\s+|\w+|[^\w\s]")


def compare(before: dict, now: dict) -> dict:
    """{title, cover, abbr, list}: title ist der frühere Buchtitel, falls geändert, cover und abbr sagen, ob sich Deckblatt oder
    Abkürzungsverzeichnis geändert haben. In älteren Releases fehlt abbr.
    Jeder Eintrag in list hat id, nr, title, was, kinds, lines.

    lines sind die geänderten Absätze, jeder als Stücke {op: "" | "del" | "ins", t}.
    """
    old_topics, new_topics = links.flat(before), links.flat(now)
    old = {t["id"]: t for t in old_topics}
    kept = {t["id"] for t in new_topics}
    moved = _moved(old_topics, new_topics)

    def say(text: str, book: dict) -> str:
        return links.plain(text, book, "Link zu {url}", "Link zu {nr} {title}")

    result = []
    for t in new_topics:
        o = old.get(t["id"])
        if not o:
            result.append({"id": t["id"], "nr": t["nr"], "title": t["title"], "was": None, "kinds": ["neu"], "lines": []})
            continue
        lines = [[{**piece, "t": say(piece["t"], before if piece["op"] == "del" else now)} for piece in line]
                 for line in _lines(_read(o), _read(t))]
        if not lines and tables.words({"text": o["text"]}) != tables.words({"text": t["text"]}):
            same = figures.readable(o["text"]) == figures.readable(t["text"])
            lines = [[{"op": "", "t": "Ein Bild wurde ausgetauscht." if same else "Nur die Formatierung wurde geändert."}]]
        if not lines and o.get("tables") != t.get("tables"):
            lines = [[{"op": "", "t": "Nur die Gestaltung der Tabelle wurde geändert."}]]
        kinds = [kind for kind, yes in (("geaendert", lines), ("umbenannt", o["title"] != t["title"]), ("verschoben", t["id"] in moved)) if yes]
        if not kinds and o["nr"] != t["nr"]:
            kinds = ["nummer"]
        if kinds:
            result.append({"id": t["id"], "nr": t["nr"], "title": t["title"], "was": {"nr": o["nr"], "title": o["title"]},
                           "kinds": kinds, "lines": lines})
    for t in old_topics:
        if t["id"] not in kept:
            result.append({"id": t["id"], "nr": None, "title": None, "was": {"nr": t["nr"], "title": t["title"]}, "kinds": ["entfallen"],
                           "lines": [[{"op": "del", "t": say(p, before)}] for p in _read(t)]})
    return {"title": before["title"] if before["title"] != now["title"] else None, "cover": before.get("cover") != now.get("cover"),
            "abbr": before.get("abbr", []) != now.get("abbr", []), "list": result}


def _read(topic: dict) -> list[str]:
    """Was man liest: Farbe, Fett, Kursiv und das Zeichen für eine Überschrift zählen beim Vergleich nicht mit."""
    rows = tables.words({"text": figures.readable(topic["text"])})
    return [re.sub(r"\A#{1,6} +", "", marks.bare(p)) for p in rows] + tables.words({**topic, "text": ""})


def summary(entries: list[dict]) -> str:
    """„2 neu, 1 geändert“"""
    names = {**{k: v.lower() for k, v in KINDS.items()}, "nummer": "nur neu nummeriert"}
    counts = ((sum(kind in e["kinds"] for e in entries), name) for kind, name in names.items())
    return ", ".join(f"{n} {name}" for n, name in counts if n)


def as_text(changes: dict | None) -> str:
    """Für den Chat. [-…-] entfernt, {+…+} neu."""
    if changes is None:
        return "Dies ist das erste Release, es gibt keine früheren Änderungen."
    marks = {"": "{}", "del": "[-{}-]", "ins": "{{+{}+}}"}
    rows = [f"Änderungen gegenüber Release {changes['from']['n']}. [-…-] wurde entfernt, {{+…+}} ist neu."]
    for e in changes["list"]:
        head = f"[{e['nr']}] {e['title']}" if e["nr"] else f"(früher {e['was']['nr']}) {e['was']['title']}"
        before = f" (vorher {e['was']['nr']} {e['was']['title']})" if e["was"] and e["nr"] else ""
        rows.append(f"{head}: {', '.join(KINDS[k] for k in e['kinds'])}{before}")
        rows += ["  " + "".join(marks[p["op"]].format(p["t"]) for p in line) for line in e["lines"]]
    if changes["cover"]:
        rows.append("Das Deckblatt wurde geändert.")
    if changes.get("abbr"):
        rows.append("Das Abkürzungsverzeichnis wurde geändert.")
    return "\n".join(rows) if len(rows) > 1 else rows[0] + "\nKeine."


def _moved(old: list[dict], new: list[dict]) -> set[str]:
    """Anderes Kapitel, oder andere Reihenfolge unter den Abschnitten, die es in beiden Ständen gibt."""
    parents = {t["id"]: t["parent"] for t in old}
    moved = {t["id"] for t in new if parents.get(t["id"], t["parent"]) != t["parent"]}
    for parent in {t["parent"] for t in new}:
        after = [t["id"] for t in new if t["parent"] == parent and t["id"] in parents and t["id"] not in moved]
        before = [t["id"] for t in old if t["id"] in set(after)]
        moved |= {item for op, items in _diff(before, after) if op == "ins" for item in items}
    return moved


def _diff(a: list, b: list):
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            yield "", a[i1:i2]
        else:
            if i2 > i1:
                yield "del", a[i1:i2]
            if j2 > j1:
                yield "ins", b[j1:j2]


def _lines(a: list[str], b: list[str]) -> list[list[dict]]:
    """Nur die geänderten Absätze. Ähnliche werden Wort für Wort verglichen, andere stehen ganz als alt und neu da."""
    result = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        removed, added = a[i1:i2], b[j1:j2]
        for i in range(max(len(removed), len(added))):
            pair = removed[i:i + 1], added[i:i + 1]
            words = _words(pair[0][0], pair[1][0]) if pair[0] and pair[1] else None
            result += [words] if words else [[{"op": op, "t": t}] for op, part in zip(("del", "ins"), pair) for t in part]
    return result


def _words(a: str, b: str) -> list[dict] | None:
    x, y = _TOKEN.findall(a), _TOKEN.findall(b)
    if len(x) * len(y) > 4_000_000:
        return None
    pieces = [(op, "".join(items)) for op, items in _diff(x, y)]
    both = sum(len(t.strip()) for op, t in pieces if not op)
    sizes = len(a), len(b)
    if both < min(sizes) * .4 or both < max(sizes) * .2:
        return None   # kaum Gemeinsames
    # Nur ein Leerzeichen zwischen zwei Änderungen: zusammenziehen, sonst wechselt es Wort für Wort
    result, removed, added = [], "", ""
    for i, (op, t) in enumerate(pieces):
        if op == "del":
            removed += t
        elif op == "ins":
            added += t
        elif not t.strip() and removed and added and i + 1 < len(pieces):
            removed, added = removed + t, added + t
        else:
            result += [{"op": o, "t": s} for o, s in (("del", removed), ("ins", added)) if s] + [{"op": "", "t": t}]
            removed = added = ""
    return result + [{"op": o, "t": s} for o, s in (("del", removed), ("ins", added)) if s]

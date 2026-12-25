"""Änderungen eines Release gegenüber dem vorherigen Release desselben Buchs.

Verglichen wird über die feste id jedes Abschnitts. Umbenannte oder neu nummerierte Abschnitte gelten deshalb nicht als
entfallen und neu.
"""
import re
from difflib import SequenceMatcher

import figures
import links
import marks
import sbom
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
        (o, o_parts), (t, t_parts) = sbom.split(o), sbom.split(t)
        lines = [[{**piece, "t": say(piece["t"], before if piece["op"] == "del" else now)} for piece in line]
                 for line in _lines(_read(o), _read(t))]
        if not lines and tables.words({"text": o["text"]}) != tables.words({"text": t["text"]}):
            same = figures.readable(o["text"]) == figures.readable(t["text"])
            lines = [[{"op": "", "t": "Ein Bild wurde ausgetauscht." if same else "Nur die Formatierung wurde geändert."}]]
        if not lines and o.get("tables") != t.get("tables"):
            lines = [[{"op": "", "t": "Nur die Gestaltung der Tabelle wurde geändert."}]]
        if not lines and o.get("type") != t.get("type"):
            lines = [[{"op": "", "t": "Die Art des Abschnitts wurde geändert."}]]
        lines += sbom.lines(o_parts, t_parts) if o_parts != t_parts else []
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
            "layout": before.get("layout") != now.get("layout"), "abbr": before.get("abbr", []) != now.get("abbr", []), "concepts": _concepts(before, now), "list": result}


def _concepts(before: dict, now: dict) -> dict | None:
    """Namen der Begriffe, die dazukamen, sich änderten oder wegfielen: {neu, geaendert, entfallen}. None: alles gleich."""
    old, new = before.get("concepts") or {}, now.get("concepts") or {}
    if old == new:
        return None

    def read(model: dict) -> dict:
        ways = lambda key: sorted((x["source"], x["verb"], x["target"]) for x in model.get("links", []) if key in (x["source"], x["target"]))   # noqa: E731
        return {e["id"]: (e, ways(e["id"])) for e in model.get("concepts", [])}
    a, b = read(old), read(new)
    name = lambda e: e[0]["texts"]["de"]["name"]   # noqa: E731
    return {"neu": [name(b[k]) for k in b if k not in a], "geaendert": [name(b[k]) for k in b if k in a and a[k] != b[k]], "entfallen": [name(a[k]) for k in a if k not in b]}


def concepts_text(found: dict) -> str:
    """„Begriffsmodell: neu Port, Server.“ Dasselbe in static/js/changes.js."""
    few = lambda names: ", ".join(names[:12]) + (f" und {len(names) - 12} weitere" if len(names) > 12 else "")   # noqa: E731
    parts = [f"{word} {few(found[k])}" for k, word in (("neu", "neu"), ("geaendert", "geändert"), ("entfallen", "entfallen")) if found[k]]
    return "Begriffsmodell: " + ("; ".join(parts) or "Bezeichnungen geändert") + "."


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
    if changes.get("layout"):
        rows.append("Das Layout wurde geändert.")
    if changes.get("abbr"):
        rows.append("Das Abkürzungsverzeichnis wurde geändert.")
    if changes.get("concepts"):
        rows.append(concepts_text(changes["concepts"]))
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

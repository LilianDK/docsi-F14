"""Links im Text: [Text](#abschnitts-id) oder [Text](https://…). Gültig sind nur Abschnitte desselben Buchs.

Dieselben Regeln gelten in der Oberfläche (static/js/links.js).
"""
import re

LINK = re.compile(r"\[([^\[\]\n]+)\]\((#[\w-]+|(?:https?://|mailto:)[^\s()<>\"]+)\)")


def flat(book: dict) -> list[dict]:
    """Alle Abschnitte eines Buchs in Lesereihenfolge, mit Nummer und id des Kapitels."""
    result = []
    for i, chapter in enumerate(book["chapters"], 1):
        result.append({**chapter, "nr": str(i), "parent": ""})
        result += [{**s, "nr": f"{i}.{j}", "parent": chapter["id"]} for j, s in enumerate(chapter.get("sections", []), 1)]
    return result


def plain(text: str, book: dict, web: str = "{url}", topic: str = "siehe [{nr}]") -> str:
    """Links durch lesbaren Text ersetzen."""
    topics = {t["id"]: t for t in flat(book)}

    def show(match: re.Match) -> str:
        label, target = match.groups()
        if target[0] != "#":
            return f"{label} ({web.format(url=target)})"
        found = topics.get(target[1:])
        return f"{label} ({topic.format(nr=found['nr'], title=found['title']) if found else 'Link defekt'})"
    return LINK.sub(show, text)

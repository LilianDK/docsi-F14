r"""Auszeichnungen im Text: **fett**, *kursiv*, ~~durchgestrichen~~, `Code` und [Text]{u rot auf-grau}. \* steht für das Zeichen selbst.

Dieselben Regeln gelten in der Oberfläche (static/js/markdown.js). Links stehen in links.py.
"""
import re

import links

INKS = ("tuerkis", "gruen", "rot", "violett", "grau")
TONES = {"hinweis": "note", "tipp": "tip", "achtung": "warning"}   # Hinweiskasten: wie er in Sphinx heißt
_ESCAPE = re.compile(r"\\([*~`\[\]]|\\(?=[*~`\[\]\\]))")
_CODE = re.compile(r"`([^`\n]+)`")
_SPAN = re.compile(r"\[((?:\\.|[^\[\]\\\n]|\\|\[[^\[\]\n]+\]\([^\s()]+\))+?)\]\{([a-z -]+)\}")
_BOTH = re.compile(r"\*\*\*(?=[^\s*])((?:\\.|[^\n])+?)(?<!\s)\*\*\*")
_BOLD = re.compile(r"\*\*(?=\S)((?:\\.|[^\n])+?)(?<!\s)\*\*(?!\*(?!\*))")
_STRIKE = re.compile(r"~~(?=\S)((?:\\.|[^\n])+?)(?<!\s)~~")
_ITALIC = re.compile(r"\*(?=[^\s*])((?:\\.|[^*\n\\]|\\)+?)(?<!\s)\*(?![\w*])")
START = re.compile(r"\\*(?:#{1,6}\s|\s*(?:[-*•]|\d{1,4}[.)])\s|\s*(?:`{3}|~{3})|>)")   # so beginnt eine Zeile, die mehr ist als Text. Ein \ davor hebt das auf
_TONE = re.compile(r">\s*\[!(\w+)\]\s*$")
_NEXT = re.compile(r"[\\`\[*~]")


def pieces(text: str, on: dict | None = None) -> list[dict]:
    """Stücke {t, b, i, u, s, m, c, g, to, raw}: fett, kursiv, unterstrichen, durchgestrichen, Code, Farbe, Hintergrund, Linkziel."""
    on, out, at, plain = on or {}, [], 0, ""

    def flush() -> None:
        nonlocal plain
        if plain:
            out.append({"t": plain, **on})
        plain = ""

    while at < len(text):
        ch, m, marks = text[at], None, None
        if ch == "\\" and (m := _ESCAPE.match(text, at)):
            plain, at = plain + m[1], at + 2
            continue
        if ch == "`" and (m := _CODE.match(text, at)):
            flush()
            out.append({"t": m[1], **on, "m": 1})
        elif ch == "[" and (m := links.LINK.match(text, at)):
            flush()
            out.append({"t": m[1], **on, "to": m[2], "raw": m[0]})
        else:
            if ch == "[" and (m := _SPAN.match(text, at)):
                marks = names(m[2])
            elif ch == "*" and (m := _BOTH.match(text, at)):
                marks = {"b": 1, "i": 1}
            elif ch == "*" and (m := _BOLD.match(text, at)):
                marks = {"b": 1}
            elif ch == "~" and (m := _STRIKE.match(text, at)):
                marks = {"s": 1}
            elif ch == "*" and not re.search(r"[\w*]$", plain) and (m := _ITALIC.match(text, at)):
                marks = {"i": 1}
            if marks is None:
                stop = _NEXT.search(text, at + 1)
                end = stop.start() if stop else len(text)
                plain, at = plain + text[at:end], end
                continue
            flush()
            out += pieces(m[1], {**on, **marks})
        at = m.end()
    flush()
    return out


def names(text: str) -> dict | None:
    """Was in den geschweiften Klammern steht. None: unbekannt, die Stelle bleibt gewöhnlicher Text."""
    on = {}
    for name in text.split():
        if name in "bius" and len(name) == 1:
            on[name] = 1
        elif name in INKS:
            on["c"] = name
        elif name.startswith("auf-") and name[4:] in INKS:
            on["g"] = name[4:]
        else:
            return None
    return on or None


def bare(text: str, code: bool = False) -> str:
    """Ohne Auszeichnung, Links bleiben als [Text](Ziel) stehen. code: `Code` bleibt markiert. Codeblöcke bleiben, wie sie sind."""
    out, fence, note = [], "", False
    for line in text.split("\n"):
        mark = re.match(r"\s*(`{3,}|~{3,})", line)
        if mark or fence:
            if mark:
                fence = "" if fence and mark[1].startswith(fence) else fence or mark[1]
            out.append(line)
            continue
        if (tone := _TONE.match(line)) and tone[1].lower() in TONES:
            note = True
            out.append(f"{tone[1].capitalize()}:")
            continue
        note = note and line.startswith(">")
        if note:
            line = re.sub(r"^>\s?", "", line)
        elif line.startswith("\\") and START.match(line):
            line = line[1:]
        out.append("".join(p.get("raw") or (f"`{p['t']}`" if code and p.get("m") else p["t"]) for p in pieces(line)))
    return "\n".join(out)

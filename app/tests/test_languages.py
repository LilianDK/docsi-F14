"""Englische Oberfläche: Zu jedem deutschen Text gibt es eine Übersetzung mit denselben Werten, auch zu den Fehlern, die der Server schickt."""
import ast
import json
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
JS = APP / "static/js"
TEXT = r'"((?:[^"\\]|\\.)*)"'


def english() -> dict[str, str]:
    source = (JS / "en.js").read_text(encoding="utf-8")
    return json.loads("{" + source.split("T.english = {", 1)[1].rsplit("};", 1)[0] + "}")


def used() -> dict[str, str]:
    """Text -> Datei, für alle festen Aufrufe von T() und den festen Text der Seite."""
    found = {}
    for file in [*JS.glob("*.js"), APP / "static/website/seite.js"]:
        if file.name in ("en.js", "text.js"):
            continue
        source = file.read_text(encoding="utf-8")
        texts = re.findall(rf"\bT(?:\.d)?\({TEXT}", source) + [t for pair in re.findall(rf"\bT\([^\"()]+\? {TEXT} : {TEXT}", source) for t in pair]
        found.update({json.loads(f'"{t}"'): file.name for t in texts if t})
    page = re.sub(r"(?s)<!--.*?-->|<script.*?</script>|^.*<body>", "", (APP / "static/index.html").read_text(encoding="utf-8"))
    texts = re.findall(r'(?:aria-label|title|placeholder|alt)="([^"]+)"', page) + re.findall(r">([^<]+)<", page)
    found.update({t.strip(): "index.html" for t in texts if re.search(r"[A-Za-zÄÖÜäöü]{2}", t)})
    return found


def _sentence(node) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in node.values)
    return None


def refusals() -> dict[str, str]:
    """Sätze aus „raise …Error("…")“ und „raise HTTPException(400, "…")“: Text mit {} -> Datei."""
    found = {}
    for file in APP.rglob("*.py"):
        if "tests" in file.parts or file.name in ("local_mode.py", "backup.py", "config.py"):
            continue
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
                for arg in node.exc.args:
                    text = _sentence(arg)
                    if text and " " in text and re.search(r"[.?]$", text):
                        found[text] = file.name
    return found


def test_every_text_of_the_page_has_an_english_one():
    words = english()
    assert len(used()) > 700
    assert not {t: f for t, f in used().items() if t not in words}


def test_values_stand_on_both_sides():
    wrong = [k for k, v in english().items() if set(re.findall(r"\{\w+\}", k)) != set(re.findall(r"\{\w+\}", v)) or not v.strip()]
    assert not wrong


def test_refusals_of_the_server_have_an_english_one():
    words = {re.sub(r"\{\w+\}", "{}", k) for k in english()}
    assert len(refusals()) > 60
    assert not {t: f for t, f in refusals().items() if t not in words}


def test_release_notes_have_the_same_versions_in_english():
    versions = [re.findall(r"^### (\d[\d.]*)$", (APP / name).read_text(encoding="utf-8"), re.M) for name in ("RELEASE_NOTES.md", "RELEASE_NOTES.en.md")]
    assert versions[0] == versions[1]

"""Das Aussehen steht nur in static/design, und die Seite lädt nichts von fremden Servern."""
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "static"
OWN = [STATIC / "index.html", *(STATIC / "css").glob("*.css"), *(STATIC / "js").glob("*.js")]


def test_no_colors_or_fonts_outside_design():
    for file in OWN:
        text = re.sub(r"/\*.*?\*/", "", file.read_text(encoding="utf-8"), flags=re.S)
        found = re.findall(r"(?<!&)#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3})\b(?!-)|\b(?:rgba?|hsla?|oklch)\(|@font-face|font-family:(?! *var)[^;]+", text, re.I)
        assert not found, (file.name, found)


def test_variables_exist():
    known = set(re.findall(r"(--[\w-]+)\s*:", "".join(f.read_text(encoding="utf-8") for f in [STATIC / "design/theme.css", *OWN])))
    for file in OWN:
        used = set(re.findall(r"var\((--[\w-]+)\)", file.read_text(encoding="utf-8")))
        assert used <= known, (file.name, used - known)


def test_page_loads_only_own_files():
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    files = re.findall(r'(?:src|href)="([^"#]+)"', page)
    assert files and all((STATIC / f).exists() for f in files), [f for f in files if not (STATIC / f).exists()]
    assert not any("cdn" in f.read_text(encoding="utf-8").lower() for f in OWN)


def test_corners_use_one_value():
    for file in OWN:
        found = re.findall(r"border-radius:\s*([^;}]+)", file.read_text(encoding="utf-8"))
        assert all(value.strip() == "0" or "var(--radius)" in value for value in found), (file.name, found)

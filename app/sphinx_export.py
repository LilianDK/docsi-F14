"""Projekt als fertiges Sphinx-Projekt (ZIP) ausgeben. Gebaut wird es beim Anwender: HTML, PDF oder EPUB."""
import io
import re
import zipfile

from audiences import AUDIENCES

CONF = """# Von docsi-F14 erzeugt
project = {name!r}
language = "de"
extensions = ["myst_parser"]
exclude_patterns = ["_build", "README.txt"]
html_theme = "alabaster"
html_copy_source = False  # Quelltexte nicht mit ausliefern
html_theme_options = {{"link": "#2b6cd4", "sidebar_header": "#0b1f3d", "sidebar_link": "#1f5fbf"}}
"""

README = """Dokumentation bauen:

  pip install sphinx myst-parser
  sphinx-build -b html . _build/html

Danach _build/html/index.html öffnen. PDF (braucht LaTeX): sphinx-build -M latexpdf . _build
"""


def build_zip(project: dict, audience_ids: list[str], reference: bool) -> bytes:
    """Nur die gewählten Zielgruppen kommen ins Archiv. Seiten ohne Text fehlen."""
    pages = {a: project["pages"][a]["text"] for a in AUDIENCES if a in audience_ids and a in project["pages"]}
    files = {"conf.py": CONF.format(name=project["name"]), "README.txt": README}
    for audience, text in pages.items():
        files[f"{audience}.md"] = f"# {AUDIENCES[audience]['title']}\n\n{safe_markdown(text)}\n"
    entries = list(pages)
    if reference:
        entries.append("referenz/index")
        names = [m["name"] for m in project["modules"]]
        files["referenz/index.md"] = "# Referenz\n\n" + _toctree(names)
        for m in project["modules"]:
            files[f"referenz/{m['name']}.md"] = _module_page(m)
    files["index.md"] = f"# {_escape(project['name'])}\n\n" + _toctree(entries)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(path, content)
    return buffer.getvalue()


def safe_markdown(text: str) -> str:
    """MyST-Direktiven wie ```{include} entschärfen: KI-Text darf beim Bauen keine Dateien einbinden."""
    return re.sub(r"([`~:]{3,})[ \t]*\{[^}\n]*\}?", r"\1text", text)


def _toctree(entries: list[str]) -> str:
    return "```{toctree}\n:maxdepth: 2\n\n" + "\n".join(entries) + "\n```\n"


def _escape(text: str) -> str:
    return re.sub(r"([\\`*_{}\[\]<>#$])", r"\\\1", text)


def _block(text: str, language: str) -> str:
    """Codeblock, dessen Zaun länger ist als jeder Zaun im Text."""
    fence = "`" * max(3, *(len(run) + 1 for run in re.findall(r"`+", text)), 3)
    return f"{fence}{language}\n{text}\n{fence}\n"


def _module_page(module: dict) -> str:
    parts = [f"# {_escape(module['name'])}\n", f"Datei: `{module['path']}`\n"]
    parts.append(_block(module["doc"], "text") if module["doc"] else "*Ohne Beschreibung.*\n")
    for item in module["items"]:
        if item["public"]:
            parts.append(f"## {item['kind']} {_escape(item['name'])}\n\n" + _block(item["signature"], "python"))
            parts.append(_block(item["doc"], "text") if item["doc"] else "*Ohne Beschreibung.*\n")
    return "\n".join(parts)

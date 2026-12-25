r"""Was im Code steht und in die Dokumentation gehört, und was sich zwischen zwei Ständen geändert hat.

read()     Textdateien eines Archivs, ohne Zugangsdaten, erzeugte Dateien und fremden Code
facts()    Einstellungen, Endpunkte, Ports, Abhängigkeiten, Tabellen, Schalter und Module: {Schlüssel: Fakt}
compare()  Änderungen zwischen zwei Ständen, ohne Vorgänger alles, was es gibt

Der Code wird nur gelesen, nie ausgeführt. Ohne KI: Dieselben Dateien ergeben immer dieselbe Liste.
Ein Fakt ist {kind, name, value, path, line}. Eine Änderung ist {key, kind, change: new|changed|gone, title, says, detail, path, line, needs, target}:
says ist die Aussage, die jetzt gilt, needs sind die Wörter, die in der Dokumentation dazu stehen müssen.
"""
import ast
import difflib
import json
import re
from pathlib import PurePosixPath

import inventory

MAX_FILE, MAX_FILES = 300_000, 6000
MAX_DETAIL = 3000   # Zeichen eines Diffs, die gespeichert werden und an die KI gehen
CODE = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".vue", ".svelte", ".java", ".kt", ".go", ".rs", ".cs", ".php", ".rb", ".c", ".h", ".cpp", ".hpp",
        ".scala", ".swift", ".sh", ".ps1", ".sql", ".r"}
CONFIG = {".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".properties", ".json", ".tf", ".md", ".rst", ".txt", ".env", ".example"}
NAMES = {"dockerfile", "makefile", "jenkinsfile", ".env.example", "go.mod", "gemfile"}
SKIP = inventory.SKIP_DIRS | {"vendor", "third_party", "target", "coverage", ".idea", ".vscode", ".next", "bower_components"}
LOCKS = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "cargo.lock", "composer.lock", "go.sum"}
_TEST = re.compile(r"(^|/)(tests?|__tests__|spec|testdata|fixtures|e2e)/|(^|/)(test_[^/]*|[^/]*(_test|\.test|\.spec)\.\w+|conftest\.py)$", re.I)
_SECRET_FILE = re.compile(r"(^|/)(\.env(\..+)?|.*\.(pem|key|p12|pfx|jks|kdbx)|id_[a-z0-9]+|.*secrets?\.(ya?ml|json|toml|env)|\.npmrc|\.pypirc|\.netrc|credentials.*)$", re.I)
_EXAMPLE = re.compile(r"\.env\.(example|sample|template|dist)$", re.I)
_SECRET_NAME = re.compile(r"passw|secret|token|api_?key|private|credential", re.I)
_SECRET_VALUE = re.compile(r"""((?:passw\w*|secret\w*|token\w*|api_?key\w*|credential\w*)["']?\s*[:=]\s*["']?)([^\s"',;]{6,})""", re.I)

# Wohin ein Fakt gehört. Was hier fehlt, hat keinen festen Platz
TARGETS = {"setting": "kern-configuration", "endpoint": "kern-schnittstellen", "port": "kern-installation", "dependency": "kern-abhaengigkeiten",
           "table": "kern-datenfelder", "option": "kern-administration"}
KINDS = {"setting": "Einstellung", "endpoint": "Endpunkt", "port": "Port", "dependency": "Abhängigkeit", "table": "Datenbanktabelle", "option": "Schalter",
         "module": "Modul", "code": "Code", "stale": "Nur in der Dokumentation"}


def wanted(name: str) -> bool:
    path = PurePosixPath(name.replace("\\", "/"))
    low = path.name.lower()
    if SKIP & set(path.parts[:-1]) or low.startswith("._") or low in LOCKS or ".min." in low or _hidden(name):
        return False
    return path.suffix.lower() in CODE | CONFIG or low in NAMES or low.startswith("dockerfile")


def _hidden(name: str) -> bool:
    return bool(_SECRET_FILE.search(name.replace("\\", "/"))) and not _EXAMPLE.search(name)


def texts(files: dict[str, bytes]) -> tuple[dict[str, str], list[str]]:
    """Lesbare Textdateien, dazu Hinweise auf Ausgelassenes."""
    found, notes = {}, []
    for path in sorted(files):
        data = files[path]
        if len(data) > MAX_FILE:
            notes.append(f"{path}: zu groß für den Vergleich")
        elif b"\0" not in data[:4000]:
            found[path] = data.decode("utf-8", errors="replace").replace("\r\n", "\n")
    return found, notes


# ---------- Fakten ----------
_SETTING = [re.compile(p) for p in (
    r"""(?:os\.)?getenv\(\s*["']([A-Z][A-Z0-9_]{2,})["'](?:\s*,\s*([^)\n]*?))?\s*\)""",
    r"""os\.environ(?:\.get\(\s*|\[)\s*["']([A-Z][A-Z0-9_]{2,})["'](?:\s*,\s*([^)\n]*?))?\s*[)\]]""",
    r"""process\.env\.([A-Z][A-Z0-9_]{2,})(?:\s*(?:\|\||\?\?)\s*([^;,)\n]+))?""",
    r"""System\.getenv\(\s*"([A-Z][A-Z0-9_]{2,})"()\s*\)""", r"""os\.(?:Getenv|LookupEnv)\(\s*"([A-Z][A-Z0-9_]{2,})"()\s*\)""",
    r"""\$\{([A-Z][A-Z0-9_]{2,})(?::?-|:)([^}\n]*)\}""")]
_ENV_LINE = re.compile(r"^\s*#?\s*([A-Z][A-Z0-9_]{2,})=(.*)$", re.M)
_ENDPOINT = [re.compile(p) for p in (
    r"""@\w+(?:\.\w+)*\.(get|post|put|patch|delete)\(\s*["'](/[^"'\s]*)["']""",
    r"""\b(?:app|router|server|api)\.(get|post|put|patch|delete)\(\s*["'`](/[^"'`\s]*)["'`]""",
    r"""@(Get|Post|Put|Patch|Delete)Mapping\(\s*(?:value\s*=\s*|path\s*=\s*)?["'](/?[^"'\s]*)["']""")]
_ROUTE = re.compile(r"""@\w+\.route\(\s*["'](/[^"'\s]*)["'](?:[^)\n]*methods\s*=\s*\[([^\]]*)\])?""")
_TABLE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"`\[]?(\w+(?:\.\w+)?)[\"`\]]?\s*\((.*?)\)\s*(?:;|\"\"\"|$)", re.I | re.S | re.M)
_OPTION = re.compile(r"""add_argument\(\s*(?:["']-\w["']\s*,\s*)?["'](--[a-z][\w-]*)["']""")
_CONSTRAINT = re.compile(r"(PRIMARY|FOREIGN|UNIQUE|CHECK|CONSTRAINT|INDEX|KEY)\b", re.I)


def facts(files: dict[str, str]) -> dict[str, dict]:
    found: dict[str, dict] = {}

    def add(kind: str, name: str, value: str, path: str, at: int, text: str) -> None:
        old = found.get(f"{kind}:{name}")
        if not old or not old["value"] and value:   # der erste Fund mit einem Wert zählt, Code geht vor Konfiguration
            found[f"{kind}:{name}"] = {"kind": kind, "name": name, "value": value, "path": path, "line": text.count("\n", 0, at) + 1}

    order = sorted((p for p in files if not _TEST.search(p)), key=lambda p: (PurePosixPath(p).suffix.lower() not in CODE, p.count("/"), p))
    for path in order:
        text, low, suffix = files[path], PurePosixPath(path).name.lower(), PurePosixPath(path).suffix.lower()
        if suffix in (".md", ".rst", ".txt") and not low.startswith("requirements"):
            continue
        for pattern in _SETTING:
            for m in pattern.finditer(text):
                add("setting", m[1], _default(m[1], m[2] or ""), path, m.start(), text)
        if _EXAMPLE.search(path):
            for m in _ENV_LINE.finditer(text):
                add("setting", m[1], _default(m[1], m[2]), path, m.start(), text)
        if suffix in CODE:
            for pattern in _ENDPOINT:
                for m in pattern.finditer(text):
                    add("endpoint", f"{m[1].upper()} /{m[2].lstrip('/')}", "", path, m.start(), text)
            for m in _ROUTE.finditer(text):
                for method in re.findall(r"[A-Z]+", m[2] or "GET"):
                    add("endpoint", f"{method} {m[1]}", "", path, m.start(), text)
            for m in _OPTION.finditer(text):
                add("option", m[1], "", path, m.start(), text)
            for m in _TABLE.finditer(text):
                add("table", m[1], ", ".join(_columns(m[2])), path, m.start(), text)
            if len(text.strip()) > 40 and low != "__init__.py":
                add("module", path, _summary(path, text), path, 0, text)
        if low.startswith("dockerfile"):
            for m in re.finditer(r"^\s*EXPOSE\s+(\d+)", text, re.M | re.I):
                add("port", f"{path}", m[1], path, m.start(), text)
        if "compose" in low and suffix in (".yml", ".yaml"):
            for m in re.finditer(r"""^\s*-\s*["']?(?:[\d.]+:)?(\d{2,5}):(\d{2,5})["']?\s*$""", text, re.M):
                add("port", f"{path} ({m[2]})", m[1], path, m.start(), text)
        if re.fullmatch(r"requirements[\w.-]*\.txt", low):
            for m in re.finditer(r"^([A-Za-z0-9][\w.-]*)(?:\[[^\]]*\])?\s*(?:[=~<>!]=?=?\s*([\w.*]+))?", text, re.M):
                add("dependency", m[1], m[2] or "", path, m.start(), text)
        if low == "package.json":
            for name, version in _packages(text).items():
                add("dependency", name, version, path, max(0, text.find(f'"{name}"')), text)
    return found


def _default(name: str, raw: str) -> str:
    raw = raw.strip()
    if _SECRET_NAME.search(name):
        return ""   # Vorgaben für Zugangsdaten zeigt docsi nicht
    if m := re.fullmatch(r"""["']([^"']*)["']""", raw):
        return m[1][:120]
    return raw[:120] if re.fullmatch(r"[\w.:/@%+,-]+", raw) and raw not in ("None", "undefined", "null") else ""


def _columns(body: str) -> list[str]:
    parts, depth, row = [], 0, ""
    for ch in re.sub(r"--[^\n]*", "", body):
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts, row = [*parts, row], ""
        else:
            row += ch
    return [m[1] for p in [*parts, row] if (m := re.match(r"\s*[\"`\[]?(\w+)", p)) and not _CONSTRAINT.match(p.strip())]


def _packages(text: str) -> dict[str, str]:
    try:
        found = json.loads(text)
        return {n: str(v).lstrip("^~>=") for n, v in (found.get("dependencies") or {}).items()}
    except (ValueError, AttributeError):
        return {}


def _summary(path: str, text: str) -> str:
    """Erster Satz der Beschreibung am Anfang einer Datei."""
    if path.endswith(".py"):
        try:
            doc = ast.get_docstring(ast.parse(text)) or ""
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            doc = ""
    else:
        m = re.match(r"\s*(?:#!.*\n)?\s*(?:/\*+(.*?)\*/|((?:\s*(?://|#|--)[^\n]*\n)+))", text, re.S)
        doc = re.sub(r"^\s*(?:\*|//|#|--)\s?", "", (m[1] or m[2] or ""), flags=re.M).strip() if m else ""
    return doc.strip().split("\n\n")[0].replace("\n", " ")[:300]


# ---------- Vergleich ----------
def compare(old: dict[str, str] | None, new: dict[str, str]) -> tuple[list[dict], int]:
    """(Änderungen, Zahl der ausgelassenen Test-Dateien)."""
    before, now = facts(old) if old is not None else {}, facts(new)
    rows, told = [], set()   # told: Dateien, deren Änderung ein Fakt schon ganz erklärt
    for key in sorted(before.keys() | now.keys(), key=_order):
        a, b = before.get(key), now.get(key)
        if a and b and (a["value"] == b["value"] or a["kind"] == "module"):
            continue
        rows.append(_fact(key, a, b))
        if key.startswith("module:"):
            told.add((b or a)["path"])
    if old is None:
        return rows, sum(bool(_TEST.search(p)) for p in new)
    skipped = 0
    for path in sorted(old.keys() | new.keys()):
        a, b = old.get(path, ""), new.get(path, "")
        if a == b or path in told:
            continue
        if _TEST.search(path):
            skipped += 1
            continue
        if PurePosixPath(path).suffix.lower() not in CODE:
            continue   # Konfiguration und Texte: Was zählt, steht schon in den Fakten
        diff = [line for line in difflib.unified_diff(a.split("\n"), b.split("\n"), lineterm="", n=2)][2:]
        real = [x for x in diff if x[:1] in "+-" and x[1:].strip() and not re.match(r"\s*(#|//|\*|/\*)", x[1:])]
        if not real:
            continue   # nur Leerzeilen oder Kommentare
        rows.append({"key": f"code:{path}", "kind": "code", "change": "changed", "title": f"Geändert in {path}", "says": f"In der Datei {path} wurde Code geändert.",
                     "detail": mask("\n".join(diff))[:MAX_DETAIL], "path": path, "line": _first(diff), "needs": [], "target": "", "name": path, "value": "", "was": ""})
    return rows, skipped


def _order(key: str) -> tuple:
    kind, name = key.split(":", 1)
    return list(KINDS).index(kind), name


def _first(diff: list[str]) -> int:
    m = next((m for x in diff if (m := re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", x))), None)
    return int(m[1]) if m else 1


def mask(text: str) -> str:
    """Fest eingetragene Zugangsdaten unkenntlich machen."""
    return _SECRET_VALUE.sub(lambda m: m[1] + "…", text)


def _fact(key: str, a: dict | None, b: dict | None) -> dict:
    f = b or a
    kind, name, value, was = f["kind"], f["name"], b["value"] if b else "", a["value"] if a else ""
    word, shown = KINDS[kind], f"`{name}`"
    if kind == "port":
        shown = f"aus `{name}`"
    if not b:
        title = f"{word} {shown} entfällt"
        says = f"{'Den Port' if kind == 'port' else 'Es gibt nicht mehr:'} {word if kind != 'port' else ''} {shown}{' gibt es nicht mehr' if kind == 'port' else ''}.".replace("  ", " ")
        needs = [was] if kind == "port" else name.split(" ", 1) if kind == "endpoint" else [PurePosixPath(name).name if kind == "module" else name]   # was nicht mehr dastehen soll
    elif a:
        title = f"{word} {shown}: {was or 'ohne Vorgabe'} → {value or 'ohne Vorgabe'}"
        says = {"setting": f"Die Einstellung {shown} hat den Standardwert {value or '(leer)'}, vorher {was or '(leer)'}.",
                "port": f"Der Dienst läuft auf Port {value}, vorher Port {was}.",
                "dependency": f"Das Projekt nutzt {shown} in Version {value}, vorher {was}.",
                "table": f"Die Datenbanktabelle {shown} hat die Felder {value}. {_fields(was, value)}"}.get(kind, f"{word} {shown}: {value}")
        needs = [x for x in ("" if kind == "port" else name.split(".")[-1], *(_new_fields(was, value) if kind == "table" else [value])) if x]
    else:
        title = f"{word} {shown}" + {"setting": f", Standard {value}" if value else "", "port": f": {value}", "dependency": f" {value}".rstrip(), "table": f" mit {len(value.split(', '))} Feldern"}.get(kind, "")
        says = {"setting": f"Es gibt die Einstellung {shown}" + (f", Standardwert {value}." if value else "."), "endpoint": f"Es gibt den Endpunkt {shown}.",
                "port": f"Der Dienst läuft auf Port {value}.", "dependency": f"Das Projekt braucht {shown}" + (f" in Version {value}." if value else "."),
                "table": f"Die Datenbanktabelle {shown} hat die Felder {value}.", "option": f"Es gibt den Schalter {shown}.",
                "module": f"Das Modul {shown}: {value}" if value else f"Es gibt das Modul {shown}."}[kind]
        needs = [value] if kind == "port" else name.split(" ", 1) if kind == "endpoint" else [PurePosixPath(name).name if kind == "module" else name]
    return {"key": key, "kind": kind, "change": "new" if not a else "changed" if b else "gone", "title": title, "says": says, "detail": "", "path": f["path"], "line": f["line"],
            "needs": needs, "target": TARGETS.get(kind, ""), "name": name, "value": value, "was": was}


def _new_fields(was: str, value: str) -> list[str]:
    return [x for x in value.split(", ") if x not in was.split(", ")]


def _fields(was: str, value: str) -> str:
    new, gone = _new_fields(was, value), _new_fields(value, was)
    return " ".join(x for x in (f"Neu: {', '.join(new)}." if new else "", f"Entfallen: {', '.join(gone)}." if gone else "") if x)


# ---------- Gegenrichtung ----------
_DOC_NAME = re.compile(r"`((?:GET|POST|PUT|PATCH|DELETE) /[^`\s]+|/api/[^`\s]+|[A-Z][A-Z0-9]*_[A-Z0-9_]+|[\w./-]+/[\w-]+\.(?:py|js|ts|java|go|sql|sh|ya?ml|toml))`|^([A-Z][A-Z0-9]*_[A-Z0-9_]+)$")


def stale(spots: list[dict], files: dict[str, str]) -> list[tuple[str, dict]]:
    """Technische Namen aus der Dokumentation, die im Code nirgends vorkommen: (Name, Stelle)."""
    code, found = "\n".join([*files, *files.values()]), {}
    for spot in spots:
        for part in spot["text"].split(" | ") if spot["kind"] == "table" else [spot["text"]]:
            for m in _DOC_NAME.finditer(part.strip()):
                name = m[1] or m[2]
                plain = re.sub(r"^[A-Z]+ ", "", name)
                if plain not in code and re.sub(r"[{<:][^/]*", "", plain).rstrip("/") not in code:
                    found.setdefault(name, spot)
    return list(found.items())

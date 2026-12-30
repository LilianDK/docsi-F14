"""Vollständige Bestandsaufnahme eines Python-Projekts.

Der Code wird nur gelesen (ast), nie importiert oder ausgeführt.
"""
import ast
import io
import zipfile
from pathlib import PurePosixPath

SKIP_DIRS = {".git", ".venv", "venv", "env", "node_modules", "__pycache__", "site-packages", "build", "dist", ".tox"}
MAX_FILES = 3000
MAX_README_CHARS = 8000
EMPTY = {"modules": [], "readme": "", "notes": []}   # Projekt ohne Code


class InventoryError(Exception):
    """Der Upload lässt sich nicht auswerten."""


def read_sources(uploads: list[tuple[str, bytes]], max_bytes: int) -> tuple[dict[str, bytes], list[str]]:
    """Python-Dateien und READMEs aus einzelnen Dateien und ZIP-Archiven holen. Liefert (Dateien, Hinweise)."""
    files: dict[str, bytes] = {}
    notes: list[str] = []
    total = 0
    for name, data in uploads:
        if not name.lower().endswith(".zip"):
            if _wanted(name):
                files[name] = data
            else:
                notes.append(f"{name}: übersprungen, keine Python-Datei")
            continue
        try:
            archive = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise InventoryError(f"{name} ist kein lesbares ZIP-Archiv.") from None
        for info in archive.infolist():
            if info.is_dir() or not _wanted(info.filename):
                continue
            try:
                with archive.open(info) as entry:
                    content = entry.read(max_bytes - total + 1)  # Größenangabe im ZIP kann falsch sein
            except (RuntimeError, NotImplementedError, zipfile.BadZipFile, OSError):
                notes.append(f"{info.filename}: nicht lesbar (beschädigt oder passwortgeschützt)")
                continue
            total += len(content)
            if total > max_bytes:
                raise InventoryError("Das Archiv ist entpackt zu groß.")
            files[info.filename] = content
            if len(files) > MAX_FILES:
                raise InventoryError(f"Mehr als {MAX_FILES} Dateien im Archiv.")
    return _strip_common_root(files), notes


def unpack(data: bytes, wanted, max_bytes: int, max_files: int, strip: bool = True) -> dict[str, bytes]:
    """Alle gewünschten Dateien eines ZIP-Archivs, mit strip ohne den gemeinsamen Ordner. wanted(name) entscheidet."""
    try:
        archive, files, total = zipfile.ZipFile(io.BytesIO(data)), {}, 0
    except zipfile.BadZipFile:
        raise InventoryError("Das ist kein lesbares ZIP-Archiv.") from None
    for info in archive.infolist():
        if info.is_dir() or not wanted(info.filename):
            continue
        try:
            with archive.open(info) as entry:
                content = entry.read(max_bytes - total + 1)   # Größenangabe im ZIP kann falsch sein
        except (RuntimeError, NotImplementedError, zipfile.BadZipFile, OSError):
            continue
        total += len(content)
        if total > max_bytes or len(files) >= max_files:
            raise InventoryError("Das Archiv ist entpackt zu groß oder hat zu viele Dateien.")
        files[info.filename] = content
    return _strip_common_root(files) if strip else files


def _wanted(name: str) -> bool:
    path = PurePosixPath(name.replace("\\", "/"))
    if SKIP_DIRS & set(path.parts[:-1]) or path.name.startswith("._"):
        return False
    return path.suffix == ".py" or path.name.lower() in ("readme.md", "readme.rst", "readme.txt")


def _strip_common_root(files: dict[str, bytes]) -> dict[str, bytes]:
    """GitHub-Archive packen alles in einen Ordner "projekt-main/": weglassen, außer er ist selbst ein Paket."""
    parts = [PurePosixPath(name.replace("\\", "/")).parts for name in files]
    roots = {p[0] for p in parts}
    if len(roots) != 1 or any(len(p) < 2 for p in parts) or (next(iter(roots)), "__init__.py") in parts:
        return {"/".join(p): data for p, data in zip(parts, files.values())}
    return {"/".join(p[1:]): data for p, data in zip(parts, files.values())}


def build(files: dict[str, bytes]) -> dict:
    """Module, Klassen und Funktionen mit Signatur und Docstring erfassen."""
    modules, notes = [], []
    for path in sorted(p for p in files if p.endswith(".py")):
        try:
            tree = ast.parse(files[path])
        except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
            notes.append(f"{path}: nicht auswertbar ({exc.__class__.__name__})")
            continue
        items: list[dict] = []
        _collect(tree.body, "", True, items)
        modules.append({"name": _module_name(path), "path": path, "doc": ast.get_docstring(tree) or "", "items": items})
    if not modules:
        raise InventoryError("Keine auswertbaren Python-Dateien gefunden.")
    return {"modules": modules, "readme": _readme(files), "notes": notes}


def _module_name(path: str) -> str:
    parts = list(PurePosixPath(path).with_suffix("").parts)
    if len(parts) > 1 and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _readme(files: dict[str, bytes]) -> str:
    found = sorted((p for p in files if not p.endswith(".py")), key=lambda p: (p.count("/"), p))
    return files[found[0]].decode("utf-8", errors="replace")[:MAX_README_CHARS] if found else ""


def _collect(body: list[ast.stmt], prefix: str, parent_public: bool, items: list[dict]) -> None:
    for node in body:
        if not isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        name = prefix + node.name
        public = parent_public and not node.name.startswith("_")
        is_class = isinstance(node, ast.ClassDef)
        items.append({"kind": "Klasse" if is_class else "Methode" if prefix else "Funktion", "name": name,
                      "signature": _signature(node), "doc": ast.get_docstring(node) or "", "public": public,
                      "line": node.lineno})
        if is_class:
            _collect(node.body, name + ".", public, items)


def _signature(node) -> str:
    if isinstance(node, ast.ClassDef):
        bases = ", ".join(ast.unparse(b) for b in [*node.bases, *node.keywords])
        return f"class {node.name}({bases})" if bases else f"class {node.name}"
    start = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"{start} {node.name}({ast.unparse(node.args)}){returns}"


def coverage(modules: list[dict]) -> dict:
    """Anteil der Module und öffentlichen Elemente mit Docstring, dazu die Lücken."""
    total, missing = 0, []
    for m in modules:
        entries = [(m["name"], 1, m["doc"])]
        entries += [(f"{m['name']}.{i['name']}", i["line"], i["doc"]) for i in m["items"] if i["public"]]
        total += len(entries)
        missing += [{"name": name, "path": m["path"], "line": line} for name, line, doc in entries if not doc]
    return {"total": total, "documented": total - len(missing), "missing": missing}

"""Softwarebestandteile (SBOM) eines Projekts: Datei einlesen, als Tabelle ins Kapitel „Softwarebestandteile“ stellen, zwei Stände vergleichen.

Gelesen werden CycloneDX und SPDX (JSON) und als Ersatz Lock-Dateien. Es wird nichts ausgeführt und nichts aus dem Internet geholt.
Was die Datei nicht sagt, bleibt „unbekannt“. Die Tabelle entsteht erst beim Lesen und trägt das Merkmal auto. Beim Einfrieren kommt sie ins Release.
"""
import hashlib
import json
import re
import tomllib

import books
import database as db
import links

MOST = 20_000                 # Bestandteile je Datei
MAX_BYTES = 20 * 1024 * 1024
HEAD = ("Name", "Version", "Lizenz", "Hersteller", "Eingebunden")
UNKNOWN = "unbekannt"
_SECTION = "-sbom"            # so endet die id des Kapitels aus book_template.EXTRA_CHAPTERS


class SbomError(ValueError):
    """Die Datei lässt sich nicht auswerten."""


# ---------- Datei lesen: [(Name, Version, Lizenz, Hersteller, direkt)], direkt ist None, wenn die Datei es nicht sagt ----------
def read(name: str, data: bytes) -> dict:
    """{items, note}. note sagt, was der Datei fehlt."""
    if len(data) > MAX_BYTES:
        raise SbomError("Die Datei ist zu groß.")
    try:
        text = data.decode("utf-8-sig")
        items, note = _parts(name.lower().rsplit("/", 1)[-1], text)
    except SbomError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError) as exc:
        raise SbomError("Diese Datei lässt sich nicht lesen. Möglich sind CycloneDX und SPDX als JSON und gängige Lock-Dateien.") from exc
    # Dieselbe Fassung zählt einmal. Direkt eingebunden geht vor
    found: dict[tuple, tuple] = {}
    for name_, version, licence, maker, direct in items:
        row = (_text(name_), _text(version), _text(licence), _text(maker), direct)
        if row[0] and (row[:2] not in found or direct and not found[row[:2]][4]):
            found[row[:2]] = row
    if not found:
        raise SbomError("In dieser Datei stehen keine Bestandteile.")
    if len(found) > MOST:
        raise SbomError(f"Mehr als {MOST} Bestandteile in einer Datei.")
    return {"items": sorted(found.values(), key=lambda r: (r[0].lower(), r[1])), "note": note}


def _text(value) -> str:
    return re.sub(r"\s+", " ", value).strip()[:300] if isinstance(value, str) else ""


def _parts(name: str, text: str) -> tuple[list, str]:
    if name.endswith((".toml", ".lock")) and name != "composer.lock":
        if name == "yarn.lock":
            raise SbomError("yarn.lock wird nicht gelesen. Erzeugen Sie eine SBOM im Format CycloneDX oder SPDX.")
        return [(p["name"], p.get("version"), "", "", None) for p in tomllib.loads(text)["package"] if not _local(p)], "aus einer Lock-Datei, ohne Lizenzen und Hersteller"
    if name.endswith(".txt"):
        rows = re.findall(r"^([A-Za-z0-9][\w.-]*)(?:\[[^\]\n]*\])?[ \t]*(?:==[ \t]*([\w.!+*-]+))?", text, re.M)
        return [(n, v, "", "", None) for n, v in rows], "aus einer Paketliste, womöglich fehlen indirekte Bestandteile"
    source = json.loads(text)
    if source.get("bomFormat") == "CycloneDX":
        return _cyclonedx(source), ""
    if source.get("spdxVersion"):
        return _spdx(source), ""
    if "lockfileVersion" in source and isinstance(source.get("packages"), dict):
        root = source["packages"].get("", {})
        direct = {f"node_modules/{n}" for k in ("dependencies", "devDependencies", "optionalDependencies") for n in root.get(k, {})}
        return [(p.get("name") or path.rpartition("node_modules/")[2], p.get("version"), p.get("license"), "", path in direct)
                for path, p in source["packages"].items() if "node_modules/" in path and not p.get("link")], "aus einer Lock-Datei, ohne Hersteller"
    if "packages-dev" in source and isinstance(source.get("packages"), list):
        return [(p["name"], p.get("version"), " OR ".join(p.get("license") or []), "", None) for p in [*source["packages"], *source["packages-dev"]]], "aus einer Lock-Datei, ohne Hersteller"
    raise SbomError("Dieses Format kennt docsi nicht. Möglich sind CycloneDX und SPDX als JSON und gängige Lock-Dateien.")


def _local(package: dict) -> bool:
    """Das Projekt selbst steht in uv.lock und Cargo.lock auch als Paket."""
    source = package.get("source")
    return isinstance(source, dict) and bool({"editable", "virtual", "directory"} & set(source))


def _cyclonedx(source: dict) -> list:
    root = ((source.get("metadata") or {}).get("component") or {}).get("bom-ref")
    known = {d["ref"]: d.get("dependsOn") or [] for d in source.get("dependencies") or []}
    direct = set(known[root]) if root in known else None

    def every(parts: list):
        for p in parts:
            yield p
            yield from every(p.get("components") or [])

    def licence(p: dict) -> str:
        names = [x.get("expression") or (x.get("license") or {}).get("id") or (x.get("license") or {}).get("name") or "" for x in p.get("licenses") or []]
        return ", ".join(n for n in names if n)
    return [("/".join(x for x in (p.get("group"), p["name"]) if x), p.get("version"), licence(p),
             (p.get("supplier") or p.get("manufacturer") or {}).get("name") or p.get("publisher") or p.get("author"),
             None if direct is None else p.get("bom-ref") in direct) for p in every(source.get("components") or [])]


def _spdx(source: dict) -> list:
    ties = [(r.get("spdxElementId"), r.get("relationshipType"), r.get("relatedSpdxElement")) for r in source.get("relationships") or []]
    roots = {b for a, kind, b in ties if kind == "DESCRIBES" and a == "SPDXRef-DOCUMENT"} | set(source.get("documentDescribes") or [])
    direct = {b for a, kind, b in ties if a in roots and kind in ("DEPENDS_ON", "CONTAINS")} | {a for a, kind, b in ties if b in roots and kind == "DEPENDENCY_OF"}
    said = lambda *values: next((v for v in values if v and v not in ("NOASSERTION", "NONE")), "")   # noqa: E731
    maker = lambda v: re.sub(r"^(Organization|Person): ", "", re.sub(r"\s*\([^()]*@[^()]*\)$", "", v))   # noqa: E731
    return [(p["name"], p.get("versionInfo"), said(p.get("licenseConcluded"), p.get("licenseDeclared")), maker(said(p.get("supplier"), p.get("originator"))),
             p.get("SPDXID") in direct if direct else None) for p in source.get("packages") or [] if p.get("SPDXID") not in roots]


# ---------- Speichern und lesen ----------
def save(c, account: dict, project: str, name: str, data: bytes) -> dict:
    """Neuer Stand für alle Bücher des Projekts. Frühere Dateien bleiben nur, wenn ein Release sie nennt."""
    books.require(c, account, project, books.book_template.CORE_ID, books.EDIT)
    books.project_row(c, project)
    name = re.sub(r"[^\w. -]+", "-", name.replace("\\", "/").rsplit("/", 1)[-1])[-80:] or "sbom.json"
    found = read(name, data)
    key = hashlib.sha256(name.encode() + b"\0" + data).hexdigest()[:32]
    c.execute("UPDATE sboms SET current = 0 WHERE project = ?", (project,))
    c.execute("INSERT INTO sboms (project, id, name, file, items, note, current, who, at) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?) "
              "ON CONFLICT (project, id) DO UPDATE SET current = 1, who = excluded.who, at = excluded.at",
              (project, key, name, data, db.dumps(found["items"]), found["note"], account["id"], db.now()))
    c.execute("DELETE FROM sboms WHERE project = ?1 AND current = 0 AND id NOT IN (SELECT json_extract(content, '$.sbom.id') FROM releases WHERE project = ?1 AND json_extract(content, '$.sbom.id') IS NOT NULL)", (project,))
    return about(c, project)


def about(c, project: str) -> dict | None:
    """Der aktuelle Stand ohne seine Bestandteile."""
    row = c.execute("SELECT id, name, note, who, at, json_array_length(items) AS count FROM sboms WHERE project = ? AND current = 1", (project,)).fetchone()
    return dict(row) if row else None


def _table(row) -> dict:
    says = {True: "direkt", False: "indirekt", None: UNKNOWN}
    rows = [[{"t": v} for v in (name, version or UNKNOWN, licence or UNKNOWN, maker or UNKNOWN, says[direct])] for name, version, licence, maker, direct in json.loads(row["items"])]
    return {"caption": f"Softwarebestandteile aus {row['name']}" + (f" ({row['note']})" if row["note"] else ""), "head": 1, "widths": [], "wide": False, "auto": 1, "rows": [[{"t": h} for h in HEAD], *rows]}


def section(book_id: str, book: dict) -> dict | None:
    """Das Kapitel für die Bestandteile, falls dieses Buch es hat."""
    return next((t for chapter in book["chapters"] for t in (chapter, *chapter.get("sections", [])) if t["id"] == book_id + _SECTION), None)


def fill(c, project: str, book_id: str, book: dict) -> dict:
    """Stellt die Tabelle ans Ende ihres Kapitels und merkt sich die Datei dazu."""
    topic = section(book_id, book)
    row = topic and c.execute("SELECT * FROM sboms WHERE project = ? AND current = 1", (project,)).fetchone()
    if row:
        topic["tables"] = [*topic.get("tables", []), _table(row)]
        book["sbom"] = {"id": row["id"], "name": row["name"]}
    return book


def _row(c, account: dict, project: str, book_id: str, key: str):
    """Wer Releases lesen darf, bekommt, was in einem Release steht. Den aktuellen Stand sieht, wer die Working Version sieht."""
    books.require(c, account, project, book_id, books.RELEASES)
    row = c.execute("SELECT * FROM sboms WHERE project = ? AND id = ?", (project, key)).fetchone()
    released = row and c.execute("SELECT 1 FROM releases WHERE project = ? AND book = ? AND json_extract(content, '$.sbom.id') = ?", (project, book_id, key)).fetchone()
    if row and not released:
        books.require(c, account, project, book_id, books.COMMENT)
    if not row or not released and not (row["current"] and section(book_id, books.templates(c, project).get(book_id, {"chapters": []}))):
        raise books.NotFound("Diese Datei gibt es nicht.")
    return row


def table(c, account: dict, project: str, book_id: str, key: str) -> dict:
    return _table(_row(c, account, project, book_id, key))


def file(c, account: dict, project: str, book_id: str, key: str) -> tuple[str, bytes]:
    row = _row(c, account, project, book_id, key)
    return row["name"], row["file"]


# ---------- Vergleich ----------
def lines(before: dict | None, now: dict | None) -> list[list[dict]]:
    """Neue, entfernte und geänderte Bestandteile als Zeilen für changes.compare(). Zugeordnet wird über den Namen, nicht über die Stelle."""
    def rows(table: dict | None) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for r in (table["rows"][table["head"]:] if table else []):
            found.setdefault(r[0]["t"], []).append(" | ".join(x["t"] for x in r[1:]))
        return found
    old, new, result = rows(before), rows(now), []
    for name in sorted({*old, *new}, key=str.lower):
        gone, came = [r for r in old.get(name, []) if r not in new.get(name, [])], [r for r in new.get(name, []) if r not in old.get(name, [])]
        if len(gone) == len(came) == 1:
            a, b = gone[0].split(" | "), came[0].split(" | ")
            pieces = [{"op": "", "t": f"{name}: "}]
            for title, x, y in zip(HEAD[1:], a, b):
                if x != y:
                    pieces += [{"op": "", "t": f"{'' if len(pieces) == 1 else ', '}{title} "}, {"op": "del", "t": x}, {"op": "ins", "t": y}]
            result.append(pieces)
        else:
            result += [[{"op": op, "t": f"{name} | {r}"}] for op, part in (("del", gone), ("ins", came)) for r in part]
    return result or [[{"op": "", "t": "Die Datei mit den Softwarebestandteilen wurde erneuert, die Bestandteile sind gleich."}]]


def split(topic: dict) -> tuple[dict, dict | None]:
    """(Abschnitt ohne die Tabelle der Bestandteile, diese Tabelle)"""
    auto = next((t for t in topic.get("tables", []) if t.get("auto")), None)
    if not auto:
        return topic, None
    own = [t for t in topic["tables"] if t is not auto]
    return {**{k: v for k, v in topic.items() if k != "tables"}, **({"tables": own} if own else {})}, auto

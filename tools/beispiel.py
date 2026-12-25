"""Legt das Projekt „docsi-F14“ mit einer Beispiel-Dokumentation über die App selbst an.

Läuft über die normalen Endpunkte einer App ohne Anmeldung (LOCAL_ACCOUNT), braucht nur Python und ändert keine anderen Projekte:
    python tools/beispiel.py http://localhost:8770
Gibt es das Projekt schon, bricht das Skript ab. Mit --sbom trägt es dort nur die Bestandteile aus app/sbom.cdx.json als Tabelle ein
oder erneuert sie. Mit --diagramme hängt es die Beispiel-Diagramme und -Bilder aus beispiel/diagramme.md an die Texte an, die sie noch nicht haben.
Mit --abkuerzungen kommen die Beispiel-Abkürzungen in die Wortliste, vorhandene bleiben, wie sie sind.
Mit --begriffe kommt das Begriffsmodell aus beispiel/begriffe.json als Vorschlag dazu, Bestätigtes und selbst Geändertes bleibt.
Alles andere bleibt stehen.
"""
import http.cookiejar
import json
import re
import secrets
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
NAME = "docsi-F14"
USERS = ("endnutzer", "anwender", "nutzer", "benutzer")

COVERS = {
    "kern": {"subtitle": "Vollständige Dokumentation der App", "level": "Intern", "text": "Beispielinhalt über docsi-F14 selbst. Er zeigt, was die App heute kann."},
    "auditor": {"subtitle": "Nachweise und Fundstellen für die Prüfung", "level": "Intern"},
    "endnutzer": {"subtitle": "Lesen, schreiben und kommentieren", "level": "Intern"},
}
TERMS = [("Release", ["Freezed Version", "Freeze"]), ("Zielgruppe", ["Userrolle", "Benutzerrolle"]), ("Sprachmodell", ["LLM"])]
# (Abschnitt, Textstelle, Kommentar, Antwort, erledigt)
COMMENTS = [
    ("kern-backup", "mindestens einmal am Tag", "Reicht einmal am Tag, wenn viele Personen gleichzeitig schreiben?", "Für den Anfang ja. Im Cluster sollte das ein geplanter Auftrag übernehmen.", False),
    ("kern-entscheidungen", None, "Hier fehlt noch, warum es keine Mehrsprachigkeit gibt.", None, False),
    ("kern-updates", "Laden Sie die Seite im Browser neu", "Bitte ergänzen, wo die Versionsnummer steht.", None, True),
    ("endnutzer-anleitungen", "Prüfen Sie die Antwort an den genannten Abschnitten", "Wichtig, bitte so stehen lassen.", None, False),
]
# Änderungen nach dem ersten Release, damit der Vergleich etwas zeigt: (Abschnitt, alt, neu)
LATER = [
    ("kern-backup", "Sichern Sie mindestens einmal am Tag und vor jedem", "Prüfen Sie jede Sicherung, indem Sie ihre Größe mit der vorherigen vergleichen.\n\nSichern Sie mindestens einmal am Tag und vor jedem"),
    ("kern-updates", "und prüfen Sie die Versionsnummer.", "und prüfen Sie die Versionsnummer unten im Menü."),
    ("kern-stakeholder", None, ["Projektleitung", "Sehen, was sich zwischen zwei Ständen geändert hat", "Releases mit Liste der Änderungen"]),
]


class App:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.open = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())).open

    def send(self, method: str, path: str, body=None, kind: str = "application/json"):
        data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"{self.base}/api{path}", data, {"X-Docsi": "1", "Content-Type": kind}, method=method)
        with self.open(request, timeout=60) as answer:
            return json.loads(answer.read() or b"null")

    def upload(self, path: str, name: str, content: bytes) -> dict:
        edge = secrets.token_hex(12)
        head = f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n\r\n'.encode()
        return self.send("POST", path, head + content + f"\r\n--{edge}--\r\n".encode(), f"multipart/form-data; boundary={edge}")


def cell(text: str) -> dict:
    """Steht die ganze Zelle in `…`, wird sie als Code gesetzt. Links und Code mitten im Text bleiben Text."""
    code = re.fullmatch(r"`([^`]+)`", text)
    return {"t": code[1], "m": 1} if code else {"t": re.sub(r"\[([^\]]+)\]\(#[\w-]+\)", r"\1", text).replace("`", "")}


def read(file: str, version: str) -> dict[str, dict]:
    """Abschnitte aus einer Datei: „## Kennung“, danach Text und Tabellen („Tabelle: Titel | Breiten | quer“)."""
    topics = {}
    for part in re.split(r"^## (?=[a-z]+-[a-z-]+$)", (HERE / "beispiel" / file).read_text(encoding="utf-8").replace("{version}", version), flags=re.M)[1:]:
        topic, body = part.split("\n", 1)
        text, tables = [], []
        for line in body.strip().split("\n"):
            if line.startswith("Tabelle: "):
                caption, widths, *wide = (p.strip() for p in line[9:].split(" | "))
                tables.append({"caption": caption, "head": 1, "widths": [int(w) for w in widths.split(",")], "wide": bool(wide), "rows": []})
            elif tables and line.startswith("|"):
                tables[-1]["rows"].append([cell(c.strip()) for c in line.strip()[1:-1].split("|")])
            else:
                text.append(line)
        topics[topic] = {"title": "", "text": re.sub(r"\n{3,}", "\n\n", "\n".join(text)).strip(), "tables": tables}
    return topics


PARTS, PARTS_TOPIC = "Bestandteile und Lizenzen (SBOM)", "kern-abhaengigkeiten"


def parts_table() -> dict:
    bom = json.loads((HERE.parent / "app/sbom.cdx.json").read_text(encoding="utf-8"))
    def license_name(entry: dict) -> str:
        return entry.get("expression") or entry["license"].get("id") or entry["license"]["name"]
    rows = [[p["name"], p["version"], license_name(p["licenses"][0]), p.get("purl", "")] for p in bom["components"]]
    return {"caption": PARTS, "head": 1, "widths": [24, 14, 20, 42], "wide": False,
            "rows": [[{"t": t} for t in row] for row in [["Name", "Version", "Lizenz", "Kennung (purl)"], *rows]]}


# Abkürzungen, die in den Beispieltexten vorkommen: Kurzform, ausgeschrieben, Erklärung
SHORT = [("HTML", "Hypertext Markup Language", "Format von Webseiten"), ("HTTP", "Hypertext Transfer Protocol", "Damit spricht der Browser mit dem Server"),
         ("JSON", "JavaScript Object Notation", "Textformat für strukturierte Daten"), ("KI", "Künstliche Intelligenz", ""),
         ("PDF", "Portable Document Format", ""), ("TLS", "Transport Layer Security", "Verschlüsselt die Verbindung"),
         ("UTC", "Koordinierte Weltzeit", "Zeit ohne Zeitzone und Sommerzeit"), ("ZIP", "Gepacktes Archiv", "Mehrere Dateien in einer")]
EMPTY = {"title": "", "text": "", "tables": [], "rev": 0}


def existing(base: str) -> tuple["App", dict]:
    app = App(base)
    app.send("GET", "/session")   # meldet das örtliche Konto an
    found = next((p for p in app.send("GET", "/projects") if p["name"] == NAME), None)
    if not found:
        raise SystemExit(f"Ein Projekt „{NAME}“ gibt es noch nicht.")
    return app, found


def add_figures(base: str) -> None:
    app, found = existing(base)
    edits = app.send("GET", f"/projects/{found['id']}")["edits"]
    audiences = {a["name"].strip().lower(): a["id"] for a in app.send("GET", "/audiences")}
    user = next((audiences[n] for n in USERS if n in audiences), None)
    for topic, body in read("diagramme.md", "").items():
        if topic.startswith("endnutzer-"):
            if not user:
                continue
            topic = topic.replace("endnutzer", user, 1)
        now, line = edits.get(topic, EMPTY), re.search(r"(?:accTitle|titel): (.+)", body["text"])
        title = line[1]
        if line[0] in now["text"]:
            print(f"Schon da: {title}")
            continue
        # Bilder liegen neben der Textdatei und bekommen beim Hochladen ihre Kennung
        body["text"] = re.sub(r"(?m)^datei: (\S+\.svg)$", lambda m: "datei: " + app.upload(f"/projects/{found['id']}/books/{topic.split('-')[0]}/images", m[1], (HERE / "beispiel" / m[1]).read_bytes())["id"], body["text"])
        text = f"{now['text'].rstrip()}\n\n{body['text']}".strip()
        app.send("PUT", f"/projects/{found['id']}/topics/{topic}", {"title": now["title"], "text": text, "tables": now["tables"], "rev": now["rev"]})
        print(f"Eingefügt in {topic}: {title}")


def add_parts(base: str) -> None:
    app, found = existing(base)
    now = app.send("GET", f"/projects/{found['id']}")["edits"].get(PARTS_TOPIC, EMPTY)
    tables = [t for t in now["tables"] if t["caption"] != PARTS] + [parts_table()]
    app.send("PUT", f"/projects/{found['id']}/topics/{PARTS_TOPIC}", {"title": now["title"], "text": now["text"], "tables": tables, "rev": now["rev"]})
    print(f"„{PARTS}“ steht in {PARTS_TOPIC}, mit {len(tables[-1]['rows']) - 1} Zeilen.")


def add_abbreviations(base: str) -> None:
    app, found = existing(base)
    there = {t["short"] for t in (app.send("GET", f"/projects/{found['id']}")["terms"] or {}).values()}
    new = [t for t in SHORT if t[0] not in there]
    for short, word, note in new:
        app.send("PUT", f"/projects/{found['id']}/terms/{secrets.token_hex(16)}", {"short": short, "word": word, "note": note, "avoid": []})
    print(f"{len(new)} Abkürzungen eingetragen, {len(SHORT) - len(new)} waren schon da.")


def add_concepts(base: str) -> None:
    app, found = existing(base)
    audiences = {a["name"].strip().lower(): a["id"] for a in app.send("GET", "/audiences")}
    user = next((audiences[n] for n in USERS if n in audiences), "endnutzer")
    model = json.loads((HERE / "beispiel" / "begriffe.json").read_text(encoding="utf-8"))
    for entry in [*model["begriffe"], *model["beziehungen"]]:   # Die App kann für die Zielgruppe eine andere Kennung haben
        for place in entry["fundstellen"]:
            place["abschnitt"] = re.sub(r"^endnutzer(?=-)", user, place.get("abschnitt", ""))
        for text in entry.get("texte", {}).values():
            text["erklaerung_je_buch"] = {user if b == "endnutzer" else b: t for b, t in text["erklaerung_je_buch"].items()}
    count = app.upload(f"/projects/{found['id']}/concepts/file", "begriffe.json", json.dumps(model).encode())
    print("Begriffsmodell eingelesen: {new} neu, {changed} geändert, {same} gleich, {kept} unverändert gelassen.".format(**count))


def main(base: str) -> None:
    app = App(base)
    session = app.send("GET", "/session")
    if not session["account"]:
        raise SystemExit("Diese App verlangt eine Anmeldung. Das Skript ist für die App ohne Anmeldung (LOCAL_ACCOUNT) gedacht.")
    if any(p["name"] == NAME for p in app.send("GET", "/projects")):
        raise SystemExit(f"Ein Projekt „{NAME}“ gibt es schon, es bleibt unverändert.")
    audiences = {a["name"].strip().lower(): a["id"] for a in app.send("GET", "/audiences")}
    user = next((audiences[n] for n in USERS if n in audiences), None)

    boundary = secrets.token_hex(12)
    form = f'--{boundary}\r\nContent-Disposition: form-data; name="name"\r\n\r\n{NAME}\r\n--{boundary}--\r\n'.encode()
    project = "/projects/" + app.send("POST", "/projects", form, f"multipart/form-data; boundary={boundary}")["id"]

    # Die Datei nennt feste Kennungen, die App kann für die Zielgruppe eine andere haben
    ids = {"kern": "kern", "auditor": audiences.get("auditor"), "endnutzer": user}
    def real(text: str) -> str:
        return text if user in (None, "endnutzer") else re.sub(r"\bendnutzer(?=-[a-z])", user, text)
    saved = {}
    for book, book_id in ids.items():
        if not book_id:
            print(f"Zielgruppe „{book}“ gibt es nicht, das Buch bleibt weg.")
            continue
        for topic, body in read(f"{book}.md", session["version"]).items():
            body["text"] = real(body["text"])
            app.send("PUT", f"{project}/topics/{real(topic)}", {**body, "rev": 0})
            saved[topic] = body
        app.send("PUT", f"{project}/books/{book_id}/cover", {"settings": COVERS[book], "rev": 0})
    for word, avoid in TERMS:
        app.send("PUT", f"{project}/terms/{secrets.token_hex(16)}", {"word": word, "avoid": avoid})
    for topic, quote, text, reply, done in COMMENTS:
        if topic not in saved:
            continue
        body, full = {"id": secrets.token_hex(16), "topic": real(topic), "text": text}, saved[topic]["text"]
        if quote:
            at = full.index(quote)
            line = full[full.rfind("\n", 0, at) + 1:].split("\n")[0]
            spot = line.index(quote)
            body |= {"quote": quote, "before": line[max(0, spot - 30):spot], "after": line[spot + len(quote):][:30], "start": at}
        app.send("POST", f"{project}/comments", body)
        if reply:
            app.send("POST", f"{project}/comments", {"id": secrets.token_hex(16), "topic": real(topic), "text": reply, "parent": body["id"]})
        if done:
            app.send("PATCH", f"{project}/comments/{body['id']}", {"done": True})
    for book, book_id in ids.items():
        if book_id:
            app.send("POST", f"{project}/books/{book_id}/releases", {"why": "Beispiel", "note": f"Erster Stand zu Version {session['version']}"})
    for topic, old, new in LATER:
        body = saved[topic]
        if old:
            assert old in body["text"], topic
            body["text"] = body["text"].replace(old, new)
        else:
            body["tables"][0]["rows"].append([cell(c) for c in new])
        app.send("PUT", f"{project}/topics/{topic}", {**body, "rev": 1})
    print(f"Projekt „{NAME}“ angelegt: {len(saved)} Abschnitte, je Buch ein Release, danach {len(LATER)} Änderungen.")
    add_figures(base)
    add_abbreviations(base)
    add_concepts(base)


if __name__ == "__main__":
    address = next((a for a in sys.argv[1:] if not a.startswith("--")), "http://localhost:8770")
    (add_parts if "--sbom" in sys.argv else add_figures if "--diagramme" in sys.argv else add_abbreviations if "--abkuerzungen" in sys.argv else
     add_concepts if "--begriffe" in sys.argv else main)(address)

"""Erzeugt app/sbom.cdx.json (CycloneDX 1.6) und app/constraints.txt.

    python3.12 tools/sbom.py            nach jeder neuen Version, jedem neuen Paket und jeder neuen Datei in static/vendor
    python3.12 tools/sbom.py --pruefen  nur vergleichen, ohne Netz (läuft auch als Test)

Python-Pakete: pip löst requirements.txt für Python 3.12 auf Linux auf, mit allen indirekten Paketen, Version, Prüfsumme und Quelle.
Diese Versionen stehen auch in constraints.txt, damit das Container-Image genau dieselben bekommt. Bibliotheken der Oberfläche und
Schriften stehen in tools/sbom-extra.json. Die Debian-Pakete des Basis-Images erfasst docker-hub.yml am fertigen Image.
Lizenzen stammen aus den Paketen selbst. Was dort fehlt oder unklar ist, bleibt als „unbekannt“ stehen.
"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP, OUT, EXTRA = ROOT / "app", ROOT / "app/sbom.cdx.json", Path(__file__).with_name("sbom-extra.json")
CONSTRAINTS = APP / "constraints.txt"
SHIPPED = ("static/vendor/*.js", "static/vendor/drawio/js/app.min.js", "static/design/schriften/*.woff2", "static/design/schriften/*.ttf")   # fremde Dateien, die mit ausgeliefert werden
# Freitext aus älteren Paketen auf SPDX-Kennungen
SPDX = {"mit": "MIT", "mit license": "MIT", "apache 2.0": "Apache-2.0", "apache-2.0": "Apache-2.0", "apache software license": "Apache-2.0",
        "apache license 2.0": "Apache-2.0", "apache license, version 2.0": "Apache-2.0", "bsd-3-clause": "BSD-3-Clause", "bsd 3-clause": "BSD-3-Clause",
        "bsd-2-clause": "BSD-2-Clause", "mozilla public license 2.0 (mpl 2.0)": "MPL-2.0", "isc": "ISC",
        "isc license (iscl)": "ISC", "python software foundation license": "PSF-2.0", "psf-2.0": "PSF-2.0"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stand() -> dict[str, str]:
    """Woraus die SBOM entstanden ist. Ändert sich davon etwas, ist sie veraltet."""
    base = re.findall(r"^FROM (\S+)", (APP / "Dockerfile").read_text(encoding="utf-8"), re.M)[-1]   # die letzte Stufe wird ausgeliefert
    files = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for pattern in SHIPPED for p in sorted(APP.glob(pattern))}
    lines = [re.sub(r"\s*#.*", "", x).strip() for x in (APP / "requirements.txt").read_text(encoding="utf-8").splitlines()]
    return {"version": (APP / "VERSION").read_text().strip(), "basis": base, "requirements": sha("\n".join(filter(None, lines)).encode()), **files}


def check() -> list[str]:
    """Was an der SBOM nicht mehr stimmt."""
    if not OUT.exists():
        return ["Die SBOM fehlt."]
    known = {p["name"].removeprefix("docsi:"): p["value"] for p in json.loads(OUT.read_text(encoding="utf-8"))["metadata"]["properties"]}
    now = stand()
    listed = {e["file"] for e in json.loads(EXTRA.read_text(encoding="utf-8"))}
    shipped = {k for k in now if k.startswith("app/")}
    return [f"Geändert: {k}" for k in sorted(now.keys() | known.keys()) if now.get(k) != known.get(k)] + \
           [f"Nicht in tools/sbom-extra.json: {f}" for f in sorted(shipped - listed)]


def license_of(meta: dict) -> str:
    """Kennung nach SPDX oder „unbekannt“."""
    if meta.get("license_expression"):
        return meta["license_expression"]
    text = (meta.get("license") or "").strip()
    if text.lower() in SPDX:
        return SPDX[text.lower()]
    found = {c.split(" :: ")[-1] for c in meta.get("classifier", []) if c.startswith("License ::")}
    names = {SPDX.get(c.lower()) for c in found}
    return names.pop() if len(names) == 1 and None not in names else "unbekannt"


def component(kind: str, name: str, version: str, license_id: str, purl: str, url: str, digest: str, note: str = "") -> dict:
    simple = re.fullmatch(r"[A-Za-z0-9.-]+", license_id) and license_id != "unbekannt"
    entry = {"license": {"id": license_id}} if simple else {"license": {"name": "unbekannt"}} if license_id == "unbekannt" else {"expression": license_id}
    return {"type": kind, "bom-ref": purl or f"{name}@{version}", "name": name, "version": version, **({"description": note} if note else {}),
            **({"hashes": [{"alg": "SHA-256", "content": digest}]} if digest else {}), "licenses": [entry], **({"purl": purl} if purl else {}),
            "externalReferences": [{"type": "distribution", "url": url}]}


def python_packages() -> tuple[list[dict], dict[str, list[str]], list[str]]:
    """(Komponenten, Abhängigkeiten, direkte Pakete) laut pip, ohne etwas zu installieren."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "venv", tmp + "/v"], check=True)
        subprocess.run([tmp + "/v/bin/pip", "install", "-q", "--upgrade", "pip", "packaging"], check=True)
        subprocess.run([tmp + "/v/bin/pip", "install", "-q", "--dry-run", "--ignore-installed", "--only-binary", ":all:", "--platform", "manylinux2014_x86_64", "--platform",
                        "manylinux_2_28_x86_64", "--python-version", "3.12", "--target", tmp + "/t", "--report", tmp + "/r.json", "-r", str(APP / "requirements.txt")], check=True)
        report = json.loads(Path(tmp, "r.json").read_text(encoding="utf-8"))
        names = [i["metadata"]["name"] for i in report["install"]]
        # Welche Pakete ein Paket wirklich braucht, entscheidet packaging (Bedingungen wie „nur unter Windows“)
        code = ("import json,sys;from packaging.requirements import Requirement as R;d=json.load(open(sys.argv[1]));e=dict(d['environment']);"
                "print(json.dumps({i['metadata']['name']:sorted({R(q).name for q in i['metadata'].get('requires_dist',[]) for x in ['',*i.get('requested_extras',[])] "
                "if R(q).marker is None or R(q).marker.evaluate({**e,'extra':x})}) for i in d['install']}))")
        needs = json.loads(subprocess.run([tmp + "/v/bin/python", "-c", code, tmp + "/r.json"], check=True, capture_output=True, text=True).stdout)
    plain = {re.sub(r"[-_.]+", "-", n).lower(): n for n in names}
    ref, parts = {}, []
    for item in sorted(report["install"], key=lambda i: i["metadata"]["name"].lower()):
        meta, info = item["metadata"], item["download_info"]
        name = re.sub(r"[-_.]+", "-", meta["name"]).lower()
        purl = f"pkg:pypi/{name}@{meta['version']}"
        ref[meta["name"]] = purl
        parts.append(component("library", meta["name"], meta["version"], license_of(meta), purl, info["url"], info["archive_info"]["hashes"]["sha256"]))
    tree = {ref[n]: sorted(ref[plain[k]] for q in needs[n] if (k := re.sub(r"[-_.]+", "-", q).lower()) in plain) for n in names}
    return parts, tree, [ref[i["metadata"]["name"]] for i in report["install"] if i["requested"]]


def build() -> None:
    now = stand()
    parts, tree, direct = python_packages()
    extra = json.loads(EXTRA.read_text(encoding="utf-8"))
    others = [component(e["type"], e["name"], e["version"], e["license"], e.get("purl", ""), e["url"], now[e["file"]], f"{e['note']}. Datei: {e['file']}") for e in extra]
    image, tag = now["basis"].split(":")
    others.append(component("container", image, tag, "unbekannt", f"pkg:docker/{image}@{tag}", "https://hub.docker.com/hardened-images/catalog/dhi/" + image.removeprefix("dhi.io/"), "",
                            "Basis des Container-Images. Seine Debian-Pakete stehen in der SBOM, die docker-hub.yml am fertigen Image erzeugt"))
    root = "docsi-f14"
    bom = {"$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json", "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
           "metadata": {"component": {"type": "application", "bom-ref": root, "name": root, "version": now["version"], "licenses": [{"license": {"id": "MIT"}}]},
                        "properties": [{"name": f"docsi:{k}", "value": v} for k, v in now.items()]},
           "components": parts + others,
           "dependencies": [{"ref": root, "dependsOn": sorted(direct + [o["bom-ref"] for o in others])}, *({"ref": r, "dependsOn": d} for r, d in sorted(tree.items()))]}
    bom["serialNumber"] = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(bom, sort_keys=True))}"   # gleicher Inhalt, gleiche Nummer
    OUT.write_text(json.dumps(bom, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    CONSTRAINTS.write_text("# Von tools/sbom.py erzeugt, nicht von Hand ändern: genau diese Versionen kommen ins Container-Image\n"
                           + "".join(f"{p['name']}=={p['version']}\n" for p in parts), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(parts)} Python-Pakete, {len(others)} weitere Bestandteile")
    for p in parts + others:
        name = next(iter(p["licenses"][0].values()))
        name = name if isinstance(name, str) else name.get("id") or name["name"]
        if name == "unbekannt" or re.search(r"GPL|SSPL|BUSL|CC-BY-NC", name):
            print(f"Lizenz ansehen: {p['name']} {p['version']}: {name}")


if __name__ == "__main__":
    if "--pruefen" in sys.argv:
        problems = check()
        sys.exit("Die SBOM ist veraltet, bitte tools/sbom.py ausführen.\n" + "\n".join(problems) if problems else None)
    build()

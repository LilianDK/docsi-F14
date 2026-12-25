"""Softwarebestandteile: einlesen, anzeigen, einfrieren, vergleichen."""
import json

import pytest
from conftest import browser, release

import sbom


def cyclone(**versions: str) -> bytes:
    parts = [{"type": "library", "bom-ref": n, "name": n, "version": v, "licenses": [{"license": {"id": "MIT"}}], "supplier": {"name": "Firma"}} for n, v in versions.items()]
    return json.dumps({"bomFormat": "CycloneDX", "metadata": {"component": {"bom-ref": "app", "name": "app"}}, "components": parts,
                       "dependencies": [{"ref": "app", "dependsOn": ["alpha"]}]}).encode()


def add_chapter(client, project, book="kern"):
    now = next(b for b in client.get(project).json()["books"] if b["id"] == book)
    tree = [{"id": c["id"], "type": c["type"], "sections": [{"id": s["id"], "type": s["type"]} for s in c.get("sections", [])]} for c in now["chapters"]]
    assert client.put(f"{project}/books/{book}/outline", json={"tree": [*tree, {"id": f"{book}-sbom", "type": "reference"}], "rev": now["outline"]["rev"]}).status_code == 200


def upload(client, project, data, name="sbom.json"):
    return client.post(f"{project}/sbom", files={"file": (name, data)})


def chapter(content):
    return next(c for c in content["chapters"] if c["id"].endswith("-sbom"))


@pytest.mark.parametrize("name, text, expected", [
    ("x.json", json.dumps({"spdxVersion": "SPDX-2.3", "documentDescribes": ["R"], "packages": [
        {"SPDXID": "R", "name": "app"}, {"SPDXID": "A", "name": "a", "versionInfo": "1", "licenseConcluded": "NOASSERTION", "licenseDeclared": "MIT", "supplier": "Organization: Firma (info@example.org)"},
        {"SPDXID": "B", "name": "b"}], "relationships": [{"spdxElementId": "R", "relationshipType": "DEPENDS_ON", "relatedSpdxElement": "A"}]}),
     [("a", "1", "MIT", "Firma", True), ("b", "", "", "", False)]),
    ("package-lock.json", json.dumps({"lockfileVersion": 3, "packages": {"": {"dependencies": {"a": "^1"}}, "node_modules/a": {"version": "1.2", "license": "ISC"}, "node_modules/a/node_modules/@x/b": {"version": "2"}}}),
     [("@x/b", "2", "", "", False), ("a", "1.2", "ISC", "", True)]),
    ("uv.lock", '[[package]]\nname = "app"\nversion = "0"\nsource = { editable = "." }\n[[package]]\nname = "a"\nversion = "1"\n', [("a", "1", "", "", None)]),
    ("requirements.txt", "# x\nfastapi[all]==0.1 ; python_version>'3'\nhttpx>=2\n-r other.txt\n", [("fastapi", "0.1", "", "", None), ("httpx", "", "", "", None)]),
])
def test_formats(name, text, expected):
    assert sbom.read(name, text.encode())["items"] == expected


@pytest.mark.parametrize("name, data", [("x.json", b"[]"), ("x.json", b"{}"), ("x.json", b"\xff\xfe"), ("x.json", b'{"bomFormat":"CycloneDX","components":[7]}'), ("x.lock", b"nix"), ("yarn.lock", b"a"), ("x.json", b"[" * 100_000)])
def test_refuses_what_it_cannot_read(client, project, name, data):
    assert upload(client, project, data, name).status_code == 400


def test_own_sbom_can_be_read():
    from pathlib import Path
    items = sbom.read("sbom.cdx.json", (Path(__file__).resolve().parents[1] / "sbom.cdx.json").read_bytes())["items"]
    assert any(i[0] == "fastapi" and i[4] for i in items) and any(i[4] is False for i in items)


def test_release_keeps_its_parts(client, project):
    add_chapter(client, project)
    first = upload(client, project, cyclone(alpha="1", beta="1", gamma="1")).json()
    assert first["count"] == 3
    one = release(client, project)
    second = upload(client, project, cyclone(alpha="2", beta="1", delta="1")).json()
    entry, = client.get(f"{project}/books/kern/changes").json()["changes"]["list"]
    assert ["".join(p["t"] for p in line) for line in entry["lines"]] == ["alpha: Version 12", "delta | 1 | MIT | Firma | indirekt", "gamma | 1 | MIT | Firma | indirekt"]
    frozen = client.get(f"{project}/releases/{one}").json()["content"]
    assert frozen["sbom"]["id"] == first["id"] and [r[0]["t"] for r in chapter(frozen)["tables"][0]["rows"]] == ["Name", "alpha", "beta", "gamma"]
    old = client.get(f"{project}/books/kern/sbom/{first['id']}/file")
    assert old.content == cyclone(alpha="1", beta="1", gamma="1") and old.headers["content-disposition"].startswith("attachment")
    # Ohne Release bleibt ein überholter Stand nicht liegen
    upload(client, project, cyclone(alpha="3"))
    assert client.get(f"{project}/books/kern/sbom/{second['id']}").status_code == 404


def test_only_with_chapter_and_rights(client, project, member):
    key = upload(client, project, cyclone(alpha="1")).json()["id"]
    url = f"{project}/books/kern/sbom/{key}"
    assert client.get(url).status_code == 404 and next(b for b in client.get(project).json()["books"] if b["id"] == "kern")["sbom"] is None
    add_chapter(client, project)
    assert client.get(url).status_code == 200 and client.get(f"{project}/books/auditor/sbom/{key}").status_code == 404
    released, reader, other = member("Release", kern=1), member("Lesend", kern=2), member("Auditor", auditor=3)
    assert released.get(url).status_code == 404 and reader.get(url).status_code == 200 and other.get(url).status_code == 404
    assert upload(reader, project, cyclone(alpha="1")).status_code == 404 and upload(other, project, cyclone(alpha="1")).status_code == 404
    release(client, project)
    assert released.get(url + "/file").status_code == 200
    assert browser().get(url).status_code == 401


def test_export_names_the_parts(client, project):
    import io
    import zipfile
    add_chapter(client, project)
    upload(client, project, cyclone(alpha="1.2.3"))
    archive = zipfile.ZipFile(io.BytesIO(client.get(f"{project}/books/kern/export").content))
    assert any("alpha" in archive.read(n).decode() for n in archive.namelist() if n.endswith(".md"))

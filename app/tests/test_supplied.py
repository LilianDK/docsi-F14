"""Die mitgelieferten Dokumentationen in app/projekte: vollständig, einmalig und ohne interne Angaben."""
import json
import re
from pathlib import Path

import pytest

import packages

ROOT = Path(packages.__file__).parent / "projekte"
FOLDERS = sorted(p.parent for p in ROOT.glob("*/projekt.json"))
# Interne Adressen, Zugangsdaten und Hinweise auf Schwachstellen gehören nicht in das öffentliche Repository
INTERN = re.compile(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))(?:\.\d{1,3}){2,3}\b|\.svc\b|\.cluster\.local|(?<!docker)\.internal\b|C:\\|/home/|\b(?:sk|pk|ghp|gl[p]at|dckr_pat)[-_][A-Za-z0-9]"
                    r"|ohne Anmeldung|keine Anmeldung|unverschlüsselt|Klartext|Schwachstelle", re.I)


def test_there_are_projects():
    assert len(FOLDERS) == 8


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda p: p.name)
def test_no_internal_details(folder):
    for file in [folder / "projekt.json", *folder.glob("texte/*.md")]:
        found = INTERN.search(file.read_text(encoding="utf-8"))
        assert not found, (file.name, found[0])


def test_all_are_created_with_a_release(client, project, monkeypatch):
    monkeypatch.setattr(packages, "FOLDER", ROOT)
    packages.supply()
    packages.supply()
    listed = client.get("/api/projects").json()
    assert listed[0]["id"] == project.rsplit("/", 1)[1]   # eigene Projekte stehen vor den mitgelieferten
    assert [p["name"] for p in listed[1:]] == [f.name for f in FOLDERS]
    found = {p["name"]: p["id"] for p in listed}
    for folder in FOLDERS:
        state = client.get(f"/api/projects/{found[json.loads((folder / 'projekt.json').read_text(encoding='utf-8'))['name']]}").json()
        assert state["releases"] and all(r["n"] == 1 for r in state["releases"]), folder.name

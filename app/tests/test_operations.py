"""Betrieb: SBOM, Sicherung und was an Langfuse geht."""
import re
import runpy
import sqlite3
from pathlib import Path

import backup
import config
import pytest
import tracing
import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_sbom_is_up_to_date():
    problems = runpy.run_path(str(ROOT / "tools/sbom.py"))["check"]()
    assert not problems, "Bitte python3.12 tools/sbom.py ausführen: " + ", ".join(problems)


def test_backup_is_complete_and_old_ones_go(tmp_path):
    source, folder = tmp_path / "docsi.db", tmp_path / "sicherung"
    with sqlite3.connect(source) as c:
        c.execute("CREATE TABLE t (x)")
        c.execute("INSERT INTO t VALUES ('da')")
    folder.mkdir()
    for day in range(1, 6):
        (folder / f"docsi-2020-01-0{day}-020000.db").write_bytes(b"alt")
    (folder / "eigene.db").write_bytes(b"bleibt")
    made = backup.backup(source, folder, 3)
    assert sqlite3.connect(made).execute("SELECT x FROM t").fetchone() == ("da",)
    assert sorted(p.name for p in folder.iterdir()) == ["docsi-2020-01-04-020000.db", "docsi-2020-01-05-020000.db", made.name, "eigene.db"]


class Spy:
    """Merkt sich, was an Langfuse ginge."""
    def __init__(self):
        self.seen = []

    def start_as_current_observation(self, **data):
        self.seen.append(data)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self.seen.append({"exit": error})

    def update(self, **data):
        self.seen.append(data)


@pytest.mark.parametrize("content", [False, True])
def test_tracing_sends_texts_only_on_request(monkeypatch, content):
    spy = Spy()
    monkeypatch.setattr(tracing, "_client", spy)
    monkeypatch.setattr(config, "LANGFUSE_LOG_CONTENT", content)
    with pytest.raises(ValueError), tracing.observe("llm-book-chat", input=tracing.content("GEHEIM")):
        raise ValueError("GEHEIM im Fehler")
    assert ("GEHEIM" in str(spy.seen)) == content and "ValueError" in str(spy.seen) or content


def test_content_stays_home_by_default():
    for file, value in ((".env.example", "LANGFUSE_LOG_CONTENT=false"), ("docker-compose.yml", "LANGFUSE_LOG_CONTENT:-false"), ("app/config.py", '"LANGFUSE_LOG_CONTENT", "false"')):
        assert value in (ROOT / file).read_text(encoding="utf-8")


def test_chart_knows_every_setting():
    names = {n for n in re.findall(r'os\.getenv\("([A-Z_]+)"', (ROOT / "app/config.py").read_text(encoding="utf-8"))}
    chart = (ROOT / "charts/docsif14/templates/configmap.yaml").read_text(encoding="utf-8")
    secret = {"LLM_API_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"}
    assert {n for n in names - secret - {"LOCAL_ACCOUNT", "LANGFUSE_HOST"} if n + ":" not in chart} == set()
    values = yaml.safe_load((ROOT / "charts/docsif14/values.yaml").read_text(encoding="utf-8"))
    assert values["langfuse"]["logContent"] == "false"
    pod = (ROOT / "charts/docsif14/templates/deployment-app.yaml").read_text(encoding="utf-8")
    assert '- name: LOCAL_ACCOUNT\n              value: ""' in pod and "replicas: 1" in pod


def test_example_diagrams_fit_the_books():
    """Jedes Beispiel-Diagramm gehört zu einem Abschnitt und hat Titel und Beschreibung."""
    parts = re.split(r"^## (?=[a-z]+-[a-z-]+$)", (ROOT / "tools/beispiel/diagramme.md").read_text(encoding="utf-8"), flags=re.M)[1:]
    texts = "".join((ROOT / f"tools/beispiel/{b}.md").read_text(encoding="utf-8") for b in ("kern", "endnutzer"))
    for part in parts:
        assert f"## {part.split(chr(10))[0]}\n" in texts
        assert part.count("```mermaid") + part.count("```bild") == len(re.findall("(?:accTitle|titel): ", part)) == len(re.findall("(?:accDescr|beschreibung): ", part)) == 1
        assert all((ROOT / "tools/beispiel" / name).is_file() for name in re.findall(r"^datei: (.+)$", part, re.M))

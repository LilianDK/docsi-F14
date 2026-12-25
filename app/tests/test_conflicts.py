"""Stellen finden und einordnen: Trefferqualität ohne KI und was vom Urteil des Modells übrig bleibt."""
import asyncio
import json
import sys
from pathlib import Path

import pytest

import conflicts
import llm
import tables

ROOT = Path(__file__).resolve().parents[2]
SAYS = {"kind": "Entscheidung", "text": "The port changes to 8780.", "quote": "Wir nehmen künftig Port 8780."}
ROW = {"topic": "kern-configuration", "nr": "4", "title": "Configuration", "kind": "table", "about": "Einstellungen", "text": "APP_PORT | 8770 | Port"}
TEXT = {"topic": "kern-installation", "nr": "3", "title": "Installation", "kind": "text", "about": "", "text": "Die App läuft auf Port 8770, siehe [Configuration](#kern-configuration)."}


def answer(*rows) -> str:
    return "Gern:\n" + json.dumps({"stellen": list(rows)})


def test_search_finds_the_right_topics_without_ai():
    sys.path.insert(0, str(ROOT / "tools"))
    import treffer
    examples = [e for e in json.loads((ROOT / "app/tests/conflict_examples.json").read_text(encoding="utf-8"))["examples"] if not e.get("tune")]
    result = asyncio.run(treffer.measure(examples, treffer.spots(), talk=False))
    hits, of = result["gefunden"]
    quiet, none = result["zu Recht nichts"]
    assert hits >= .9 * of and quiet >= .8 * none, result


def test_passages_include_tables_code_and_short_paragraphs():
    table = tables.norm({"caption": "Ports", "head": 1, "rows": [[{"t": "Port"}, {"t": "Dienst"}], [{"t": "8770"}, {"t": "App"}], [{"t": ""}, {"t": ""}]]})
    book = {"chapters": [{"id": "a", "title": "A", "text": "**Prüfen**\n\nKurz.\n\n```\nrun --port 1\n\nstop\n```\n\n[Tabelle 1]", "tables": [table]}]}
    found = [(s["kind"], s["text"], s["about"]) for s in conflicts.passages(book)]
    assert found == [("text", "Kurz.", "Prüfen"), ("code", "```\nrun --port 1\n\nstop\n```", "Prüfen"), ("table", "8770 | App", "Ports")]
    assert conflicts.passages(book)[2]["named"] == "Port: 8770, Dienst: App"


def test_verdict_keeps_only_what_can_be_checked():
    rows = [{"nr": 1, "urteil": "widerspruch", "sicher": True, "grund": "8770 gegen 8780", "vorschlag": "egal", "alt": "8770", "neu": "8780"},
            {"nr": 2, "urteil": "Widerspruch", "sicher": "ja", "vorschlag": "Die App läuft auf Port 8780, siehe [Configuration](#kern-configuration) und [hier](https://boese.example).", "alt": "877", "neu": "8780"},
            {"nr": 9, "urteil": "widerspruch"}, {"nr": 1, "urteil": "nichts"}, "quatsch"]
    row, text = conflicts.read(answer(*rows), SAYS, [ROW, TEXT])
    assert (row["verdict"], row["sure"], row["suggestion"]) == ("conflict", True, "APP_PORT | 8780 | Port")
    assert text["sure"] is False and text["old"] == "", "sicher nur bei true, alter Wert nur, wenn er wörtlich dasteht"
    assert text["suggestion"].endswith("und hier."), "fremde Links fallen weg"


@pytest.mark.parametrize("bad", ["Ich weiß nicht.", "{}", '{"stellen": 3}'])
def test_unreadable_answers_are_an_error(bad):
    with pytest.raises(llm.LLMAnswerError):
        conflicts.read(bad, SAYS, [ROW])


def test_a_suggestion_never_drops_lines():
    spot = {**TEXT, "text": "- Python 3.12\n- Port 8770 ist frei\n- Ein KI-Server"}
    short = {"nr": 1, "urteil": "widerspruch", "vorschlag": "- Port 8780 ist frei"}
    assert conflicts.read(answer({**short, "alt": "8770", "neu": "8780"}), SAYS, [spot])[0]["suggestion"] == spot["text"].replace("8770", "8780")
    assert conflicts.read(answer(short), SAYS, [spot])[0]["suggestion"] == ""


def test_text_after_the_answer_does_not_matter():
    extra = answer({"nr": 1, "urteil": "widerspruch"}) + '\nKorrektur: {"stellen": []} trifft es besser.'
    assert [f["verdict"] for f in conflicts.read(extra, SAYS, [ROW])] == ["conflict"]


def test_other_places_with_the_same_old_value():
    found = conflicts.read(answer({"nr": 1, "urteil": "widerspruch", "alt": "8770", "neu": "8780"}), SAYS, [ROW, TEXT])
    more = conflicts.also(found, [ROW, TEXT, {**TEXT, "text": "Version 18770"}])
    assert [(s["topic"], s["sure"], s["suggestion"][:28]) for s in more] == [("kern-installation", False, "Die App läuft auf Port 8780,")]


def test_a_passage_can_be_the_statement_and_does_not_find_itself():
    other = {**TEXT, "topic": "kern-backup", "text": "Vor der Sicherung Port 8770 schließen."}
    found = asyncio.run(conflicts.candidates({**TEXT, "kind": "Stelle"}, [TEXT, other]))
    assert [s["topic"] for s in found] == ["kern-backup"]

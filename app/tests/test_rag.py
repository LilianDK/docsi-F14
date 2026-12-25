"""„Buch fragen“: Stellen finden über Wörter, Bedeutung, Begriffsmodell und Reranker, eingrenzen, einstellen."""
import asyncio
import json
import re
import sqlite3
import zlib

import httpx
import pytest

import concepts
import config
import rag
from conftest import release, write

TEXT = lambda de, **more: {"de": {"name": de, "short": "", "also": [], "avoid": [], "note": "", **more}}   # noqa: E731
FILL = "Dieser Absatz füllt das Buch mit Text über andere Dinge, damit die Suche etwas auszuwählen hat."


@pytest.fixture
def server(monkeypatch):
    """KI-Server mit Antwort, Embeddings aus Wörtern und Reranker."""
    state = {"asked": [], "ranked": [], "embedded": [], "models": set(), "embed": 200, "rerank": None, "answer": "Steht in [1]."}

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "gemma4"}, {"id": "embed"}]})
        body = json.loads(request.content)
        if path.endswith("/embeddings"):
            state["models"].add(body["model"])
            state["embedded"] += body["input"]
            rows = [[.01 + sum(zlib.crc32(w.encode()) % 64 == i for w in re.findall(r"\w{4,}", t.lower())) for i in range(64)] for t in body["input"]]
            return httpx.Response(state["embed"], json={"data": [{"index": i, "embedding": v} for i, v in enumerate(rows)]})
        if path.endswith("/rerank"):
            state["ranked"].append(body)
            found = state["rerank"](body) if state["rerank"] else {"results": [{"index": i, "relevance_score": "ZIEL" in t} for i, t in enumerate(body["documents"])]}
            return httpx.Response(200, json=found)
        state["asked"].append(body)
        return httpx.Response(200, json={"choices": [{"message": {"content": state["answer"]}, "finish_reason": "stop"}]})
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **k: original(**{**k, "transport": httpx.MockTransport(handle)}))
    rag.llm.embed.__globals__["_paused"].clear()
    return state


def fill(client, project):
    """Ein Buch, das zu lang ist, um es ganz zu lesen."""
    for topic in ("kern-stakeholder", "kern-monitoring", "kern-wartung", "kern-updates", "kern-logging"):
        write(client, project, topic, "\n\n".join(f"{FILL} {topic} {i}." for i in range(40)))


def ask(client, project, question, book="kern", **body):
    response = client.post(f"{project}/books/{book}/chat", json={"question": question, **body})
    assert response.status_code == 200, response.text
    return response.json()


def trial(client, project, question, answer=False, **settings):
    response = client.post(f"{project}/books/kern/search", json={"question": question, "settings": settings, "answer": answer})
    assert response.status_code == 200, response.text
    return response.json()


def concept(client, project, key, name, **more):
    assert client.put(f"{project}/concepts/concept/{key}", json={"kind": "komponente", "texts": TEXT(name, **more), "rev": 0}).status_code == 200


def link(client, project, source, verb, target):
    assert client.put(f"{project}/concepts/link/{source}-{target}", json={"source": source, "verb": verb, "target": target, "rev": 0}).status_code == 200


def test_chunks_keep_tables_readable_and_the_order():
    table = {"caption": "Ports", "head": 1, "widths": [], "wide": False, "rows": [[{"t": "Dienst"}, {"t": "Port"}], *([{"t": f"Dienst {i}"}, {"t": str(i)}] for i in range(60))]}
    book = {"chapters": [{"id": "a", "title": "Eins", "text": "Erster.\n\n[Tabelle 1]\n\nDanach.", "tables": [table], "sections": [{"id": "b", "title": "Zwei", "text": "Satz eins ist hier. " * 200}]}]}
    found = rag.chunks(book, 300, False)
    assert [c["text"] for c in found if c["kind"] == "text"][:2] == ["Erster.", "Danach."]
    parts = [c for c in found if c["kind"] == "table"]
    assert len(parts) > 2 and all(c["text"].startswith("Ports\nDienst | Port\n") for c in parts)
    assert "Dienst 59 | 59" in parts[-1]["text"]
    assert all(len(c["text"]) < 700 for c in found) and found[-1]["about"] == "Eins"
    assert {c["topic"] for c in rag.chunks(book, 300, False, {"b"})} == {"b"}


def test_small_book_is_read_whole_and_a_large_one_searched(client, project, server):
    write(client, project, "kern-backup", "Die Sicherung läuft nachts um drei.")
    assert not ask(client, project, "Wann läuft die Sicherung?")["part"] and not server["embedded"]
    fill(client, project)
    found = ask(client, project, "Wann läuft die Sicherung?")
    sent = server["asked"][-1]["messages"][0]["content"]
    assert found["part"] and "nachts um drei" in sent and len(sent) < 14_000 and sent.count(FILL) < 100
    assert "Inhaltsverzeichnis" in sent and len(found["read"]) >= 1


def test_graph_finds_what_shares_no_word(client, project, server):
    fill(client, project)
    write(client, project, "kern-backup", "Tresor: Kopie um 3 Uhr.")
    concept(client, project, "app", "Zentrale", avoid=["Leitstand"])
    concept(client, project, "store", "Tresor")
    before = trial(client, project, "Was braucht der Leitstand?", meaning=False)
    assert "Tresor: Kopie um 3 Uhr." not in str([before["with"]["spots"][str(i)] for i in before["with"]["picked"]])
    link(client, project, "app", "nutzt", "store")
    found = trial(client, project, "Was braucht der Leitstand?", meaning=False)
    texts = lambda side: [found[side]["spots"][str(i)]["text"] for i in found[side]["picked"]]   # noqa: E731
    assert "Tresor: Kopie um 3 Uhr." in texts("with") and "Tresor: Kopie um 3 Uhr." not in texts("without")
    step = next(s for s in found["with"]["steps"] if s["name"] == "graph")
    assert step["facts"] == ["Zentrale nutzt Tresor"] and [c["weight"] for c in step["concepts"]] == [1, .5]
    # Dieser Beziehungsart nicht folgen, oder gar keiner
    for off in ({"without": ["nutzt"]}, {"hops": 0}):
        assert next(s for s in trial(client, project, "Was braucht der Leitstand?", meaning=False, **off)["with"]["steps"] if s["name"] == "graph")["facts"] == []
    ask(client, project, "Was braucht der Leitstand?")
    assert "Zentrale nutzt Tresor" in server["asked"][-1]["messages"][0]["content"]


def test_graph_shows_only_what_the_book_may_show(client, project, server, member):
    concept(client, project, "app", "Zentrale")
    concept(client, project, "secret", "GEHEIMTRESOR")
    link(client, project, "app", "nutzt", "secret")
    write(client, project, "auditor-einleitung", "\n\n".join(f"Die Zentrale {i}. {FILL}" for i in range(200)))
    first = release(client, project, "auditor")
    ask(member("Anna", auditor=2), project, "Was nutzt die Zentrale?", "auditor")
    assert "GEHEIMTRESOR" not in str(server["asked"]) + str(server["embedded"])
    reader = member("Leo", auditor=1)
    assert ask(reader, project, "Was nutzt die Zentrale?", "auditor", release=first)["part"]
    assert "Beziehungen aus dem Begriffsmodell" not in str(server["asked"][-1])


def test_a_release_knows_only_its_own_concepts(client, project, server):
    fill(client, project)
    first = release(client, project)
    concept(client, project, "app", "Zentrale")
    concept(client, project, "store", "Tresor")
    link(client, project, "app", "nutzt", "store")
    ask(client, project, "Was nutzt die Zentrale?", release=first)
    assert "Zentrale nutzt" not in server["asked"][-1]["messages"][0]["content"]
    second = release(client, project)
    concept(client, project, "spaeter", "Nachzügler")
    link(client, project, "app", "nutzt", "spaeter")
    ask(client, project, "Was nutzt die Zentrale?", release=second)
    sent = server["asked"][-1]["messages"][0]["content"]
    assert "Zentrale nutzt Tresor" in sent and "Nachzügler" not in sent


def test_only_confirmed_concepts_count(client, project):
    file = {"format": "docsi-begriffsmodell", "version": 1, "arten": [], "begriffe": [{"id": "app", "art": "komponente", "texte": {"de": {"name": "Zentrale"}}}]}
    assert client.post(f"{project}/concepts/file", files={"file": ("m.json", json.dumps(file).encode())}).status_code == 200
    account = {"admin": True, "id": "x"}
    with rag.db.read() as c:
        assert concepts.read(c, account, project.split("/")[-1], "kern")["concepts"]
        assert rag.graph_of(c, account, project.split("/")[-1], "kern")["concepts"] == {}


def test_reranker_puts_the_best_first(client, project, server, monkeypatch):
    fill(client, project)
    write(client, project, "kern-backup", "Sicherung Sicherung Sicherung.")
    write(client, project, "kern-fehlerdiagnose", "Eine Sicherung am ZIEL.")
    assert "LLM_RERANK_BASE_URL" in trial(client, project, "Sicherung")["with"]["steps"][-1]["note"]
    monkeypatch.setattr(config, "LLM_RERANK_BASE_URL", "http://rank/v1")
    found = trial(client, project, "Sicherung", keep=1)["with"]
    assert found["spots"][str(found["picked"][0])]["text"] == "Eine Sicherung am ZIEL."
    assert server["ranked"][0]["model"] == "bge-reranker-v2-m3" and server["ranked"][0]["query"] == "Sicherung"
    # Auch das Format von Text Embeddings Inference, und bei Unsinn geht es ohne diesen Schritt weiter
    server["rerank"] = lambda body: [{"index": i, "score": float("ZIEL" in t)} for i, t in enumerate(body["texts"])]
    assert trial(client, project, "Sicherung", keep=1)["with"]["picked"] == found["picked"]
    server["rerank"] = lambda body: {"results": [{"index": 0, "relevance_score": 1}]}
    broken = trial(client, project, "Sicherung")["with"]
    assert "unbekannten Format" in broken["steps"][-1]["note"] and broken["picked"]


def test_answer_model_can_rank(client, project, server):
    fill(client, project)
    write(client, project, "kern-backup", "Die Sicherung läuft nachts.")
    server["answer"] = 'Gern: {"reihenfolge": [2, 99, 2, 1]}'
    found = trial(client, project, "Sicherung", rerank="model")["with"]
    order = next(s for s in found["steps"] if s["name"] == "mix")["hits"]
    assert found["picked"] == [h["spot"] for h in (order[1], order[0])] if len(order) > 1 else found["picked"]
    server["answer"] = "keine Ahnung"
    assert trial(client, project, "Sicherung", rerank="model")["with"]["picked"]


def test_meaning_uses_the_chosen_model_and_survives_errors(client, project, server, data_dir):
    fill(client, project)
    write(client, project, "kern-backup", "Kopieren Sie den Datenordner.")
    client.put("/api/rag", json={"embed": "embed"})
    ask(client, project, "Datenordner kopieren")
    assert server["models"] == {"embed"}
    count = len(server["embedded"])
    ask(client, project, "Datenordner kopieren")
    assert len(server["embedded"]) == count + 1   # nur noch die Frage selbst
    write(client, project, "kern-backup", "Etwas ganz anderes.", rev=1)
    asyncio.run(rag.index(project.split("/")[-1]))
    rows = sqlite3.connect(data_dir / "docsi.db").execute("SELECT hash FROM chunk_vectors").fetchall()
    texts = [rag._document("embed", x) for x in rag.chunks({"chapters": [{"id": "x", "title": "Backup", "text": "Kopieren Sie den Datenordner."}]}, 900, False)]
    assert rows and rag._key(texts[0]) not in {r[0] for r in rows}
    server["embed"] = 500
    found = trial(client, project, "Datenordner", words=False, graph=False, embed="embed")["with"]
    assert "antwortet nicht" in found["steps"][0]["note"] and found["steps"][1]["name"] == "words"


def test_limit_to_chapters_and_comments(client, project, server):
    write(client, project, "kern-backup", "TEXT-SICHERUNG")
    write(client, project, "kern-installation", "TEXT-INSTALLATION")
    for topic, text in (("kern-backup", "KOMMENTAR-SICHERUNG"), ("kern-installation", "KOMMENTAR-INSTALLATION")):
        assert client.post(f"{project}/comments", json={"id": rag.db.new_id(), "topic": topic, "text": text}).status_code == 200
    sent = lambda **body: (ask(client, project, "Was?", **body), server["asked"][-1]["messages"][0]["content"])[1]   # noqa: E731
    everything = sent()
    assert "TEXT-SICHERUNG" in everything and "KOMMENTAR" not in everything.split("<buch>")[1]
    chapter = sent(topics=["kern-operations"], comments="with")   # ein Kapitel bringt seine Abschnitte mit
    assert "TEXT-SICHERUNG" in chapter and "KOMMENTAR-SICHERUNG" in chapter and "INSTALLATION" not in chapter
    only = sent(comments="only")
    assert "KOMMENTAR-INSTALLATION" in only and "TEXT-" not in only
    count = len(server["asked"])
    assert "keine Kommentare" in ask(client, project, "Was?", topics=["kern-wartung"], comments="only")["text"] and len(server["asked"]) == count
    assert client.post(f"{project}/books/kern/chat", json={"question": "Was?", "topics": ["auditor-einleitung"]}).status_code == 404
    first = release(client, project)
    assert "KOMMENTAR-" not in sent(release=first, comments="only")


def test_only_admins_change_the_search(client, project, server, member):
    anna = member("Anna", kern=3)
    assert [anna.get("/api/rag").status_code, anna.put("/api/rag", json={}).status_code, anna.post(f"{project}/books/kern/search", json={"question": "Was?", "settings": {}}).status_code] == [403] * 3
    assert client.put("/api/rag", json={"keep": 99}).status_code == 422
    assert client.put("/api/rag", json={"keep": 3, "graph": False}).status_code == 200
    found = client.get("/api/rag").json()
    assert found["settings"]["keep"] == 3 and found["defaults"]["keep"] == 8 and found["models"] == ["embed", "gemma4"] and found["reranker"] is False


def test_a_follow_up_searches_with_the_question_before(client, project, server):
    fill(client, project)
    write(client, project, "kern-backup", "Die Datensicherung läuft nachts.")
    history = [{"role": "user", "content": "Wann läuft die Datensicherung?"}, {"role": "assistant", "content": "Nachts."}]
    ask(client, project, "Und wie oft?", history=history)
    assert "Datensicherung läuft" in server["asked"][-1]["messages"][0]["content"]
    assert rag._follows("Was heißt das?") and not rag._follows("Welcher Port gilt?") and not rag._follows("Was macht das Release?")

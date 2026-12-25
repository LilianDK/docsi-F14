"""Token-Grenze der KI: einstellen, mitschicken, danach aufteilen und melden, was nicht passt."""
import asyncio

import config
import llm
import pytest
from conftest import browser, write
from llm import limit

MESSAGES = [{"role": "system", "content": "Regeln"}, {"role": "user", "content": "Hallo"}]
URL = "/api/llm-limit"


def ask(messages=MESSAGES):
    return asyncio.run(llm.ask("test", messages, llm.settings()))


def test_without_a_value_nothing_changes(fake_llm):
    ask()
    assert "options" not in fake_llm.requests[-1] and asyncio.run(llm.room(llm.settings())) == config.LLM_MAX_CHARS


def test_ollama_gets_the_value_with_each_request(client, fake_llm):
    fake_llm.ollama = {"num_ctx": 4096, "most": 131072}
    state = client.get(URL).json()
    assert (state["context"], state["now"], state["most"], state["applied"], state["suggested"]) == (0, 4096, 131072, True, 16384)
    saved = client.put(URL, json={"context": 16384}).json()
    assert saved["now"] == 16384 and saved["chars"] > state["chars"]
    assert ask()["text"]
    sent = fake_llm.requests[-1]
    assert sent["options"]["num_ctx"] == 16384 and sent["think"] is False and sent["truncate"] is False and sent["stream"] is False


def test_other_servers_only_know_the_value_as_a_limit(client, fake_llm):
    state = client.put(URL, json={"context": 8192}).json()
    assert not state["applied"] and state["now"] == 8192
    ask()
    assert "options" not in fake_llm.requests[-1] and "reasoning_effort" in fake_llm.requests[-1]


@pytest.mark.parametrize("ollama", [None, {"num_ctx": 4096, "most": 131072}])
def test_too_long_is_reported_and_not_sent(client, fake_llm, ollama):
    fake_llm.ollama = ollama
    client.put(URL, json={"context": 4096})
    with pytest.raises(llm.LLMAnswerError, match=r"zu lang.*4\.096.*nichts geschickt"):
        ask([{"role": "user", "content": "x" * 17_000}])
    assert not fake_llm.requests


def test_a_server_that_refuses_is_understood(client, fake_llm):
    fake_llm.ollama = {"num_ctx": 4096, "most": 131072}
    client.put(URL, json={"context": 4096})
    with pytest.raises(llm.LLMAnswerError, match="abgelehnt"):
        ask([{"role": "user", "content": "x" * 15_000}])
    assert len(fake_llm.requests) == 1


def test_the_known_limit_of_a_loaded_model_counts_without_a_setting(client, fake_llm):
    fake_llm.ollama = {"num_ctx": 4096, "most": 131072}
    with pytest.raises(llm.LLMAnswerError, match="zu lang"):
        ask([{"role": "user", "content": "x" * 17_000}])


def test_chat_and_drafts_stay_below_the_limit(client, project, fake_llm):
    fake_llm.ollama = {"num_ctx": 4096, "most": 131072}
    client.put(URL, json={"context": 4096})
    for topic in ("kern-installation", "kern-configuration", "kern-administration"):
        write(client, project, topic, "\n\n".join(f"Der Port {n} gehört zum Dienst {topic}." + " Mehr dazu." * 40 for n in range(20)))
    history = [{"role": "user", "content": "alt " * 2000}, {"role": "assistant", "content": "nein " * 2000}, {"role": "user", "content": "neu"}, {"role": "assistant", "content": "ja"}]
    assert client.post(f"{project}/books/kern/chat", json={"question": "Welcher Port gilt?", "history": history}).json()["part"]
    sent = fake_llm.requests[-1]["messages"]
    assert sum(len(m["content"]) for m in sent) <= 4096 * limit.CHARS and [m["content"] for m in sent[1:]] == ["neu", "ja", "Welcher Port gilt?"]
    draft = client.post(f"{project}/topics/auditor-anleitungen/draft").json()
    assert draft["truncated"] and sum(len(m["content"]) for m in fake_llm.requests[-1]["messages"]) <= 4096 * limit.CHARS


def test_check_on_the_server(client, fake_llm):
    fake_llm.ollama = {"num_ctx": 4096, "most": 32768}
    assert client.post(f"{URL}/test", json={"context": 65536}).status_code == 400
    result = client.post(f"{URL}/test", json={"context": 8192}).json()
    assert result["read"] is False and result["gpu"] == 0.75          # die feste Antwort nennt das Kennwort nicht
    assert client.get(URL).json()["context"] == 0                     # gespeichert ist nichts
    fake_llm.status = 500
    assert client.post(f"{URL}/test", json={"context": 8192}).status_code == 502


def test_only_administrators_and_only_sensible_values(client, member, fake_llm):
    assert member("Ben", kern=3).get(URL).status_code == 403 and browser().put(URL, json={"context": 0}).status_code == 401
    for value in (-1, 100, 2_000_000):
        assert client.put(URL, json={"context": value}).status_code == 422

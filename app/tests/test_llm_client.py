"""Was an den KI-Server geht: Feld für das Nachdenken, auch bei Servern, die es nicht kennen."""
import asyncio
import json

import config
import httpx
import pytest
from llm import client

MESSAGES = [{"role": "user", "content": "Hallo"}]


def ask():
    return asyncio.run(client.ask("test", MESSAGES, client.settings()))


def test_reasoning_is_off_by_default_and_can_be_left_out(fake_llm, monkeypatch):
    ask()
    assert fake_llm.requests[-1]["reasoning_effort"] == "none"
    monkeypatch.setattr(config, "LLM_REASONING_EFFORT", "")
    ask()
    assert "reasoning_effort" not in fake_llm.requests[-1]


@pytest.mark.parametrize("status", [400, 422])
def test_server_without_the_field_is_asked_once_more(fake_llm, monkeypatch, status):
    answer = fake_llm.handle

    def handle(request):
        if "reasoning_effort" in json.loads(request.content):
            return httpx.Response(status, json={"error": {"message": "unknown field"}})
        return answer(request)
    monkeypatch.setattr(fake_llm, "handle", handle)
    monkeypatch.setattr(httpx, "AsyncClient", _client(handle))
    assert ask()["text"]


def test_real_errors_are_still_reported(fake_llm):
    fake_llm.status = 400
    with pytest.raises(httpx.HTTPStatusError):
        ask()
    assert len(fake_llm.requests) == 2   # einmal mit, einmal ohne das Feld


def test_no_room_for_an_answer(fake_llm):
    fake_llm.answer, fake_llm.finish_reason = "", "length"
    with pytest.raises(client.LLMAnswerError, match="Platz für die Antwort"):
        ask()


def _client(handle):
    original = httpx.AsyncClient
    return lambda **k: original(**{**k, "transport": httpx.MockTransport(handle)})

"""Kleiner Fake-LLM-Server zum Testen ohne echtes Modell.

Start: uvicorn tools.mock_llm:app --port 11999, dann LLM_BASE_URL=http://localhost:11999/v1 und LLM_MODEL=mock.
"""
from fastapi import FastAPI, Request

app = FastAPI()


@app.get("/v1/models")
def models():
    return {"data": [{"id": "mock"}]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    prompt = (await req.json())["messages"][-1]["content"]
    text = ("## Überblick\n\nDas ist ein **Beispieltext** vom Fake-LLM.\n\n## Schritte\n\n1. `start` ausführen\n2. Ergebnis prüfen\n\n"
            f"- Länge der Anfrage: {len(prompt)} Zeichen\n- Offen: echter Text")
    return {"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": len(prompt) // 4, "completion_tokens": 40, "total_tokens": len(prompt) // 4 + 40}}

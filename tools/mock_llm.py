"""Kleiner Fake-LLM-Server zum Testen ohne echtes Modell.

Start: uvicorn tools.mock_llm:app --port 11999, dann LLM_BASE_URL=http://localhost:11999/v1 und LLM_MODEL=mock.
"""
import json
import re
import zlib

from fastapi import FastAPI, Request

app = FastAPI()


@app.get("/v1/models")
def models():
    return {"data": [{"id": "mock"}]}


@app.post("/v1/embeddings")
async def embeddings(req: Request):
    """Vektoren aus Wortstücken: ähnlicher Text, ähnlicher Vektor. Bedeutung kennt der Fake-Server nicht."""
    rows = []
    for text in (await req.json())["input"]:
        vector = [0.0] * 256
        for word in re.findall(r"\w{4,}", text.lower()):
            for i in range(len(word) - 3):
                vector[zlib.crc32(word[i:i + 4].encode()) % 256] += 1
        rows.append(vector if any(vector) else [1.0] * 256)
    return {"data": [{"index": i, "embedding": v} for i, v in enumerate(rows)]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    prompt = (await req.json())["messages"][-1]["content"]
    if "<zweiter" in prompt:   # Schreibhilfe: ein Hinweis soll geprüft werden
        answer = {"urteil": "doppelt", "grund": "Beide beschreiben dieselbe Sicherung.", "vorschlag": "Gesichert wird auch am Wochenende, siehe [Backup](#kern-backup)."}
        return {"choices": [{"message": {"content": json.dumps(answer, ensure_ascii=False)}, "finish_reason": "stop"}]}
    if prompt.startswith("<absatz>"):   # Schreibhilfe: umformulieren
        text = "1. Öffnen Sie die Anmeldeseite.\n2. Klicken Sie auf Speichern."
        return {"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}
    text = ("## Überblick\n\nDas ist ein **Beispieltext** vom Fake-LLM.\n\n## Schritte\n\n1. `start` ausführen\n2. Ergebnis prüfen\n\n"
            f"- Länge der Anfrage: {len(prompt)} Zeichen\n- Offen: echter Text")
    return {"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": len(prompt) // 4, "completion_tokens": 40, "total_tokens": len(prompt) // 4 + 40}}

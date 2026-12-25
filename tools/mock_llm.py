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


@app.post("/v1/rerank")
async def rerank(req: Request):
    """Anteil der Wörter der Frage, die in der Stelle vorkommen."""
    body = await req.json()
    asked = set(re.findall(r"\w{4,}", body["query"].lower()))
    return {"results": [{"index": i, "relevance_score": sum(w in t.lower() for w in asked) / max(1, len(asked))} for i, t in enumerate(body["documents"])]}


@app.post("/v1/chat/completions")
async def chat(req: Request):
    prompt = (await req.json())["messages"][-1]["content"]
    if "<stelle nr" in prompt:   # Eingang: betroffene Stellen einordnen. Der Fake-Server erkennt nur „8770“ gegen „8780“
        spots = re.findall(r'<stelle nr="(\d+)">.*?\n\n(.*?)\n</stelle>', prompt, re.S)
        rows = [{"nr": int(n), "urteil": "widerspruch", "sicher": True, "grund": "Die Dokumentation nennt 8770, das Ergebnis 8780.", "vorschlag": text.replace("8770", "8780"), "alt": "8770", "neu": "8780"}
                for n, text in spots if "8770" in text and "8780" in prompt.split("</ergebnis>")[0]]
        rows += [{"nr": int(n), "urteil": "dokumentiert", "sicher": True, "grund": "Das steht hier schon."} for n, text in spots if "unveränderlich" in text and "unveränderlich" in prompt.split("</ergebnis>")[0]]
        return {"choices": [{"message": {"content": json.dumps({"stellen": rows}, ensure_ascii=False)}, "finish_reason": "stop"}]}
    if prompt.startswith("<ergebnis>"):   # Eingang: Ergebnis als Absatz formulieren
        return {"choices": [{"message": {"content": "Die App nutzt ab der nächsten Version den Port 8780."}, "finish_reason": "stop"}]}
    if "<handbuch>" in prompt:   # Abschnitt aus einer alten Datei einordnen
        answer = {"abschnitt": "" if "Vertrieb" in prompt else "kern-administration", "grund": "Beschreibt eine Aufgabe der Verwaltung."}
        return {"choices": [{"message": {"content": json.dumps(answer, ensure_ascii=False)}, "finish_reason": "stop"}]}
    if "<diff>" in prompt:   # Code-Abgleich: eine Änderung erklären
        answer = {"aussage": "Im Eingang bleiben beim Ändern alle Zeilen erhalten.", "dokumentation": "inbox" in prompt.split("</datei>")[0]}
        return {"choices": [{"message": {"content": json.dumps(answer, ensure_ascii=False)}, "finish_reason": "stop"}]}
    if "<neue-woerter>" in prompt:   # Neue Begriffe: jedes zweite Wort gilt als Fachbegriff
        words = re.findall(r"^- (.+?): (.*)$", prompt.split("<neue-woerter>")[1], re.M)
        rows = [{"wort": w, "art": "komponente", "erklaerung": says[:80], "synonym_von": ""} for w, says in words[::2]]
        return {"choices": [{"message": {"content": json.dumps({"begriffe": rows}, ensure_ascii=False)}, "finish_reason": "stop"}]}
    if prompt.startswith("<stellen>"):   # Buch fragen: Das Antwortmodell ordnet die Stellen
        return {"choices": [{"message": {"content": json.dumps({"reihenfolge": [int(n) for n in re.findall(r"^\((\d+)\)", prompt, re.M)][::-1]})}, "finish_reason": "stop"}]}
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

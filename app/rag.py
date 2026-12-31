"""Suche für „Buch fragen“: Welche Stellen eines Buchs gehen mit der Frage an die KI?

Die Schritte, jeder einzeln abschaltbar:
  1. Wörter      gemeinsame Wortstücke, seltene zählen mehr
  2. Bedeutung   Nähe der Vektoren aus dem Embedding-Modell
  3. Graph       Begriffe der Frage im Begriffsmodell, dazu ihre Nachbarn über Beziehungen, und die Stellen, die sie nennen
  4. Mischen     Die drei Reihenfolgen werden eine: Wer in mehreren weit oben steht, gewinnt
  5. Reranker    liest Frage und Stelle zusammen und ordnet neu

Gesucht wird nur in dem Buch oder Release, das der Aufrufer schon nach den Rechten gelesen hat. Vom Begriffsmodell zählt nur Bestätigtes, das dieses Buch
zeigt. Fällt ein Schritt aus, geht es ohne ihn weiter.
"""
import array
import asyncio
import hashlib
import json
import logging
import math
import re
import time
from collections import Counter
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

import books
import concepts
import config
import conflicts
import database as db
import figures
import languages
import links
import llm
import marks
import tables
import vectors
from api.common import LLM_ERRORS

MAX_NOW = 256          # so viele fehlende Vektoren rechnet eine Frage selbst, den Rest der Hintergrund
_log = logging.getLogger("docsi.rag")
ModelName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


class Settings(BaseModel):
    """Alle Stellschrauben mit ihren Vorgaben. Adressen der Server stehen nicht hier, sondern nur in den Umgebungsvariablen."""
    model_config = ConfigDict(extra="ignore")
    whole: int = Field(8_000, ge=0, le=400_000)     # Bücher bis zu dieser Länge gehen ganz an die KI, 0: immer suchen
    size: int = Field(900, ge=200, le=4000)          # Zeichen je Stelle
    overlap: bool = False                            # letzten Absatz in der nächsten Stelle wiederholen
    words: bool = True  # nach gemeinsamen Wörtern suchen
    meaning: bool = True  # nach ähnlicher Bedeutung suchen, braucht das Embedding-Modell
    embed: ModelName = ""                            # leer: LLM_EMBED_MODEL
    graph: bool = True  # über Begriffe und Beziehungen des Begriffsmodells suchen
    hops: int = Field(1, ge=0, le=3)                 # 0: nur die Begriffe der Frage selbst
    without: list[Annotated[str, StringConstraints(max_length=60)]] = Field([], max_length=60)   # Beziehungsarten, denen die Suche nicht folgt
    facts: bool = True                               # Beziehungen der gefundenen Begriffe mit an die KI geben
    most: int = Field(20, ge=3, le=60)               # Stellen je Schritt und nach dem Mischen
    rerank: Literal["off", "server", "model"] = "server"  # wer die Treffer neu ordnet: niemand, ein eigener Server oder das Sprachmodell
    rerank_model: ModelName = ""                     # leer: LLM_RERANK_MODEL
    keep: int = Field(8, ge=1, le=30)                # Stellen, die an die KI gehen
    answer: ModelName = ""                           # leer: LLM_MODEL


def load(c) -> Settings:
    row = c.execute("SELECT value FROM app_settings WHERE name = 'rag'").fetchone()
    return Settings.model_validate(json.loads(row["value"])) if row else Settings()


def save(c, new: Settings) -> None:
    c.execute("INSERT OR REPLACE INTO app_settings (name, value) VALUES ('rag', ?)", (db.dumps(new.model_dump()),))


# ---------- Stellen ----------
def _flat(text: str) -> str:
    return figures.readable(marks.bare(text, code=True))


def chunks(book: dict, size: int, overlap: bool, only: set[str] | None = None) -> list[dict]:
    """[{topic, nr, title, about, kind, text}] in Lesereihenfolge. Tabellen bleiben mit ihrem Kopf zusammen."""
    out, over = [], {c["id"]: c["title"] for c in book["chapters"]}
    for topic in links.flat(book):
        if only is not None and topic["id"] not in only:
            continue
        where = {"topic": topic["id"], "nr": topic["nr"], "title": topic["title"], "about": over.get(topic["parent"], "")}
        now: list[str] = []

        def done() -> None:
            if now:
                out.append({**where, "kind": "text", "text": "\n\n".join(now)})
        for part in tables.flow(topic):
            if isinstance(part, dict):
                done()
                now = []
                lines = tables.lines(part)
                head = lines[:part["head"] + bool(part["caption"].strip())]
                body, rows = lines[len(head):], []
                for row in body or [""]:
                    if rows and sum(map(len, rows)) + len(row) > size:
                        out.append({**where, "kind": "table", "text": links.plain("\n".join([*head, *rows]), book)})
                        rows = []
                    rows.append(row)
                out.append({**where, "kind": "table", "text": links.plain("\n".join([*head, *rows]).strip(), book)})
                continue
            text = links.plain(_flat(part), book)
            for piece in _cut(text, size):
                if now and sum(map(len, now)) + len(piece) > size:
                    done()
                    now = now[-1:] if overlap and len(now[-1]) < size / 2 else []
                now.append(piece)
        done()
    return [c for c in out if c["text"].strip()]


def within(book: dict, chosen: list[str]) -> set[str] | None:
    """Gewählte Abschnitte, ein Kapitel bringt seine Abschnitte mit. None: das ganze Buch."""
    found = {t["id"] for t in links.flat(book) if t["id"] in chosen or t["parent"] in chosen}
    if chosen and not found:
        raise books.NotFound("Diese Kapitel gibt es nicht mehr. Bitte neu auswählen.")
    return found if chosen else None


def _cut(text: str, size: int) -> list[str]:
    """Überlange Absätze an Satzenden teilen."""
    if len(text) <= size * 1.5:
        return [text]
    out, now = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
        if now and len(now) + len(sentence) > size:
            out.append(now)
            now = ""
        now = f"{now} {sentence}".strip()
    return [p[i:i + size * 2] for p in [*out, now] if p for i in range(0, len(p), size * 2)]


def comments(c, project: str, book: dict, only: set[str] | None) -> list[dict]:
    """Kommentare als Stellen, jeder mit der Textstelle, auf die er zeigt."""
    topics = {t["id"]: t for t in links.flat(book) if only is None or t["id"] in only}
    found = []
    for r in c.execute("SELECT k.*, a.name FROM comments k LEFT JOIN accounts a ON a.id = k.who WHERE k.project = ? ORDER BY k.at", (project,)):
        if t := topics.get(r["topic"]):
            quote = json.loads(r["anchor"] or "{}").get("quote", "")
            text = f"Kommentar von {r['name'] or 'Unbekannt'}{', erledigt' if r['done'] else ''}" + (f", zu „{quote}“" if quote else "") + f": {r['text']}"
            found.append({"topic": t["id"], "nr": t["nr"], "title": t["title"], "about": "", "kind": "comment", "text": text})
    return found


# ---------- Vektoren ----------
def _key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def _document(model: str, c: dict) -> str:
    title = " › ".join(x for x in (c["about"], c["title"]) if x)
    return f"title: {title} | text: {c['text']}" if "embeddinggemma" in model.lower() else f"{title}\n{c['text']}"


def _query(model: str, question: str) -> str:
    return f"task: search result | query: {question}" if "embeddinggemma" in model.lower() else question


def _unit(vector: list[float]) -> array.array:
    length = math.sqrt(math.sumprod(vector, vector)) or 1.0
    return array.array("f", (v / length for v in vector))


async def _vectors(project: str, model: str, texts: list[str], most: int) -> dict[str, array.array]:
    """Text -> Vektor aus der Datenbank, Fehlendes wird gerechnet und gemerkt, höchstens so viele wie most."""
    def look():
        with db.read() as c:
            return {r["hash"]: array.array("f", r["data"]) for r in c.execute("SELECT hash, data FROM chunk_vectors WHERE project = ? AND model = ?", (project, model))}

    def store(new):
        with db.write() as c:
            if c.execute("SELECT 1 FROM projects WHERE id = ?", (project,)).fetchone():
                c.executemany("INSERT OR REPLACE INTO chunk_vectors (project, model, hash, data) VALUES (?, ?, ?, ?)", [(project, model, h, v.tobytes()) for h, v in new.items()])
    keys, have = {t: _key(t) for t in texts}, await asyncio.to_thread(look)
    missing = [t for t in dict.fromkeys(texts) if keys[t] not in have][:most]
    for start in range(0, len(missing), 64):
        part = missing[start:start + 64]
        new = {keys[t]: _unit(v) for t, v in zip(part, await llm.embed(part, model))}
        have |= new
        await asyncio.to_thread(store, new)
    return {t: have[k] for t, k in keys.items() if k in have}


async def index(project: str) -> None:
    """Nach dem Speichern im Hintergrund: Vektoren aller Bücher auf den Stand der Texte bringen, alte entfernen."""
    def look():
        with db.read() as c:
            s = load(c)
            model = s.embed or llm.embed_model()
            if not s.meaning or not llm.embed_ready(model):
                return s, model, None
            released = c.execute("SELECT content FROM releases WHERE project = ?", (project,)).fetchall()
            all_books = [books.complete(c, project, b) for b in books.templates(c, project)] + [json.loads(r["content"]) for r in released]
            return s, model, list(dict.fromkeys(_document(model, x) for b in all_books for x in chunks(b, s.size, s.overlap)))
    _, model, texts = await asyncio.to_thread(look)
    if texts is None:
        return
    await _vectors(project, model, texts, len(texts))

    def clean():
        wanted = {_key(t) for t in texts}
        with db.write() as c:
            old = [(project, r["model"], r["hash"]) for r in c.execute("SELECT model, hash FROM chunk_vectors WHERE project = ?", (project,)) if r["model"] != model or r["hash"] not in wanted]
            c.executemany("DELETE FROM chunk_vectors WHERE project = ? AND model = ? AND hash = ?", old)
    await asyncio.to_thread(clean)


vectors.also.append(index)


# ---------- Schritte ----------
def graph_of(c, account: dict, project: str, book: str) -> dict:
    """Bestätigte Begriffe und Beziehungen, wie dieses Buch sie zeigt: {concepts, links, verbs}."""
    if books.levels(c, account, project).get(book, 0) < books.COMMENT:   # wer nur Releases liest, sieht das Begriffsmodell nicht
        return {"concepts": {}, "links": [], "verbs": {}}
    found = concepts.read(c, account, project, book)
    known = {e["id"]: e for e in found["concepts"] if e["confirmed"]}
    return {"concepts": known, "links": [x for x in found["links"] if x["confirmed"] and x["source"] in known and x["target"] in known], "verbs": {v["id"]: v for v in found["verbs"]}}


def frozen_graph(book: dict) -> dict | None:
    """Das Begriffsmodell, das mit einem Release eingefroren wurde. None: Das Release hat keins."""
    model = book.get("concepts")
    return model and {"concepts": {e["id"]: {"texts": {k: {**t, "avoid": []} for k, t in e["texts"].items()}} for e in model["concepts"]},
                      "links": [{**x, "planned": False} for x in model["links"]], "verbs": {k: {"texts": t} for k, t in model["verbs"].items()}}


def _named(entry: dict) -> dict:
    """Beim Suchen zählen auch Wörter, die man nicht schreiben soll. Gerade danach fragen Leute."""
    return {"texts": {k: {**t, "also": [*t["also"], *t["avoid"]]} for k, t in entry["texts"].items()}}


def walk(graph: dict, question: str, hops: int, without: list[str]) -> tuple[dict[str, float], list[dict]]:
    """(Begriff -> Gewicht, benutzte Beziehungen). Begriffe der Frage zählen 1, jeder Schritt weiter die Hälfte."""
    weight = dict.fromkeys(concepts.used({k: _named(e) for k, e in graph["concepts"].items()}, question), 1.0)
    ways, edge = [], set(weight)
    for hop in range(1, hops + 1):
        near = set()
        for x in graph["links"]:
            if x["verb"] in without or not {x["source"], x["target"]} & edge:
                continue
            ways += [x] if x not in ways else []
            near |= {x["source"], x["target"]} - set(weight)
        weight |= dict.fromkeys(near, .5 ** hop)
        edge = near
    return weight, ways


def _name(entry: dict) -> str:
    return entry["texts"][languages.MAIN]["name"]


def fact(graph: dict, x: dict) -> str:
    verb = graph["verbs"].get(x["verb"])
    return f"{_name(graph['concepts'][x['source']])} {verb['texts'][languages.MAIN]['name'] if verb else x['verb']} {_name(graph['concepts'][x['target']])}" + (" (geplant)" if x["planned"] else "")


def _by_graph(graph: dict, weight: dict[str, float], spots: list[dict]) -> list[float]:
    """Je Stelle: Summe der Begriffe, die sie nennt, seltene zählen mehr."""
    known = {k: _named(graph["concepts"][k]) for k in weight}
    named = [concepts.used(known, f"{s['title']}\n{s['text']}") for s in spots]
    seen = Counter(k for ids in named for k in ids)
    return [sum(weight[k] * math.log(1 + len(spots) / seen[k]) for k in ids) for ids in named]


def mix(orders: list[list[int]], most: int) -> list[tuple[int, float]]:
    """Reihenfolgen zusammenführen (Reciprocal Rank Fusion): Es zählt der Platz, nicht die Zahl, denn die Schritte messen Verschiedenes."""
    score: dict[int, float] = {}
    for order in orders:
        for place, i in enumerate(order, 1):
            score[i] = score.get(i, 0) + 1 / (60 + place)
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))[:most]


def _best(scores: list[float], most: int) -> list[int]:
    return sorted((i for i, s in enumerate(scores) if s > 0), key=lambda i: (-scores[i], i))[:most]


async def _choose(question: str, texts: list[str], s: Settings) -> list[int]:
    """Das Antwortmodell als Reranker: Plätze der brauchbaren Stellen, beste zuerst."""
    answer = await llm.ask("llm-rerank", llm.choose_messages(question, texts, await llm.room(model_settings(s))), model_settings(s))
    try:
        order = json.JSONDecoder().raw_decode(answer["text"][answer["text"].index("{"):])[0]["reihenfolge"]
        return list(dict.fromkeys(n - 1 for n in order if type(n) is int and 0 < n <= len(texts)))
    except (ValueError, KeyError, TypeError):
        raise llm.LLMAnswerError("Die KI hat nicht im erwarteten Format geantwortet.") from None


def model_settings(s: Settings):
    found = llm.settings()
    found.model = s.answer or found.model
    return found


async def search(project: str, spots: list[dict], graph: dict, question: str, s: Settings) -> dict:
    """{found: Plätze der besten Stellen, facts, steps}. steps erklärt jeden Schritt, für das Testfeld."""
    steps, orders, facts = [], [], []

    def step(name: str, start: float, order: list[int], scores, note: str = "", **more) -> None:
        steps.append({"name": name, "ms": round((time.monotonic() - start) * 1000), "note": note, "hits": [{"spot": i, "score": round(float(scores[i]), 4)} for i in order], **more})

    async def by_words(note: str = "") -> None:
        start = time.monotonic()
        scores = await asyncio.to_thread(conflicts.word_scores, {"text": question}, spots)
        orders.append(_best(scores, s.most))
        step("words", start, orders[-1], scores, note)

    if s.words:
        await by_words()
    if s.meaning:
        start, model = time.monotonic(), s.embed or llm.embed_model()
        try:
            if not llm.embed_ready(model):
                raise llm.EmbedError
            asked = _unit((await llm.embed([_query(model, question)], model))[0])
            texts = [_document(model, x) for x in spots]
            have = await _vectors(project, model, texts, MAX_NOW)
            scores = [math.sumprod(asked, have[t]) if t in have and len(have[t]) == len(asked) else 0.0 for t in texts]
            orders.append(_best(scores, s.most))
            missing = len({t for t in texts if t not in have})
            step("meaning", start, orders[-1], scores, f"{missing} Stellen haben noch keinen Vektor, sie folgen im Hintergrund." if missing else "", model=model)
            if missing:
                vectors.index_later(project)
        except llm.EmbedError:
            step("meaning", start, [], [], "Kein Embedding-Modell eingestellt." if not model else f"Das Embedding-Modell {model} antwortet nicht.", model=model)
    if s.graph:
        start = time.monotonic()
        weight, ways = walk(graph, question, s.hops, s.without)
        scores = await asyncio.to_thread(_by_graph, graph, weight, spots) if weight else []
        if weight:
            orders.append(_best(scores, s.most))
        facts = [fact(graph, x) for x in ways][:20] if s.facts else []
        step("graph", start, orders[-1] if weight else [], scores, "" if weight else "Im Begriffsmodell ist noch nichts bestätigt." if not graph["concepts"] else "Die Frage nennt keinen bestätigten Begriff.",
             concepts=[{"name": _name(graph["concepts"][k]), "weight": w} for k, w in sorted(weight.items(), key=lambda x: -x[1])][:40], facts=facts)
    if not s.words and not any(orders):
        await by_words("Die anderen Schritte finden nichts, deshalb zählen die Wörter.")
    mixed = mix(orders, s.most)
    order = [i for i, _ in mixed]
    step("mix", time.monotonic(), order, dict(mixed))
    if s.rerank != "off" and order and not (s.rerank == "server" and not llm.rerank_ready()):
        start, texts = time.monotonic(), [f"{spots[i]['title']}\n{spots[i]['text']}" for i in order]
        try:
            if s.rerank == "server":
                rated = await llm.rerank(question, texts, s.rerank_model)
                scores = dict(zip(order, rated))
                order = sorted(order, key=lambda i: -scores[i])
            else:
                chosen = await _choose(question, texts, s)
                order = [order[n] for n in chosen]
                scores = {i: 1 / n for n, i in enumerate(order, 1)}
            step("rerank", start, order, scores, "" if order else "Der Reranker hält keine Stelle für passend.", model=s.rerank_model or config.LLM_RERANK_MODEL if s.rerank == "server" else s.answer or config.LLM_MODEL)
            order = order or [i for i, _ in mixed]
        except (llm.RerankError, *LLM_ERRORS) as exc:
            step("rerank", start, [], [], str(exc) if isinstance(exc, llm.RerankError) else llm.error_text(exc, model_settings(s)))
    elif s.rerank == "server" and order:
        steps.append({"name": "rerank", "ms": 0, "note": "Kein Reranker eingestellt (LLM_RERANK_BASE_URL), dieser Schritt entfällt.", "hits": []})
    return {"found": order[:s.keep], "facts": facts, "steps": steps}


# ---------- Was an die KI geht ----------
def _in_order(book: dict, spots: list[dict], picked: list[int], facts: list[str], room: int) -> tuple[str, list[int]]:
    """(Inhaltsverzeichnis und die gewählten Stellen in Lesereihenfolge, was davon Platz hatte). Reicht der Platz nicht, fallen die schlechtesten weg."""
    toc = "\n".join(f"[{t['nr']}] {t['title']}" + ("" if t["text"].strip() or t.get("tables") else " (noch kein Text)") for t in links.flat(book))
    size, keep = len(toc), []
    for i in picked:
        size += len(spots[i]["text"]) + 80
        if size > room and keep:
            break
        keep.append(i)
    parts, last = [], None
    for i in sorted(keep):
        s = spots[i]
        parts.append(("" if s["topic"] == last else f"[{s['nr']}] {s['title']}\n") + s["text"])
        last = s["topic"]
    known = "Beziehungen aus dem Begriffsmodell:\n" + "\n".join(f"- {f}" for f in facts) + "\n\n" if facts else ""
    return f"Inhaltsverzeichnis:\n{toc}\n\n{known}Stellen:\n\n" + "\n\n".join(parts), keep


def _whole(book: dict, extra: list[dict], only: set[str] | None, text: bool) -> str:
    parts = [f"[{t['nr']}] {t['title']}\n{tables.plain(t, book) or '(noch kein Text)'}" for t in links.flat(book) if only is None or t["id"] in only] if text else []
    return "\n\n".join([*parts, *(f"[{x['nr']}] {x['title']}\n{x['text']}" for x in extra)])


_BACK = re.compile(r"^(und|aber|and|but)\b|\b(dazu|davon|damit|dafür|dagegen|daran|darin|darauf|dabei|danach|dort|dies(e[mnrs]?)?|es|ihn|this|that|it|there)\b|\bdas\W*$", re.I)


def _follows(question: str) -> bool:
    """Bezieht sich die Frage auf die vorige („Und wie oft?“, „Was kostet das?“)? Dann sucht docsi mit beiden."""
    return len(question.split()) < 3 or bool(_BACK.search(question))


async def prepare(project: str, book: dict, extra: list[dict], graph: dict, delta: str | None, question: str, before: str, s: Settings, only: set[str] | None = None, text: bool = True, used: int = 0) -> dict:
    """{content, part, spots, picked, facts, steps}. extra: Kommentare. before: vorige Frage, sie hilft bei kurzen Nachfragen. text: Buchtext mitlesen. used: Zeichen,
    die Frage und Verlauf schon brauchen."""
    most = max(1_000, await llm.room(model_settings(s)) - used)
    changed = f"\n\n{delta[:most // 4]}" if delta else ""
    room = most - len(changed)
    everything = _whole(book, extra, only, text)
    if len(everything) <= min(s.whole, room):
        return {"content": everything + changed, "part": False, "spots": [], "picked": [], "facts": [], "steps": []}
    spots = (await asyncio.to_thread(chunks, book, s.size, s.overlap, only) if text else []) + extra
    asked = f"{before}\n{question}" if before and _follows(question) else question
    found = await search(project, spots, graph, asked, s)
    content, picked = _in_order(book, spots, found["found"], found["facts"], room)
    return {"content": content + changed, "part": True, "spots": spots, "picked": picked, "facts": found["facts"], "steps": found["steps"]}

"""Kommentare zu Abschnitten und Textstellen."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import books
import both_ways
import database as db
import languages
from api.common import Account, Id

router = APIRouter()


class NewComment(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{32}$")  # Kennung des Kommentars, die Oberfläche wählt sie
    topic: str = Field(pattern=r"^[a-z0-9-]{1,80}$")  # Abschnitt, zu dem der Kommentar gehört
    text: str = Field(min_length=1, max_length=2000)  # Text des Kommentars
    language: str = Field(languages.MAIN, pattern="^(" + "|".join(languages.LANGUAGES) + ")$")  # Sprache, in der er geschrieben ist
    parent: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")  # Kommentar, auf den geantwortet wird
    quote: str | None = Field(None, max_length=5000)  # markierte Textstelle, None = zum ganzen Abschnitt
    before: str = Field("", max_length=80)  # Text direkt vor der Stelle
    after: str = Field("", max_length=80)  # Text direkt nach der Stelle
    start: int = Field(0, ge=0)  # Anfang der Stelle im Abschnitt


class CommentDone(BaseModel):
    done: bool  # true = erledigt, false = wieder offen


def _comment(c, account: dict, project_id: str, comment_id: str):
    row = c.execute("SELECT * FROM comments WHERE project = ? AND id = ?", (project_id, comment_id)).fetchone()
    if not row:
        raise books.NotFound("Diesen Kommentar gibt es nicht mehr.")
    books.require(c, account, project_id, books.book_of_topic(c, project_id, row["topic"]), books.COMMENT)
    return row


@router.post("/api/projects/{project_id}/comments")
def add_comment(project_id: Id, body: NewComment, account: Account):
    anchor = db.dumps({"quote": body.quote, "before": body.before, "after": body.after, "start": body.start}) if body.quote else None
    with db.write() as c:
        books.require(c, account, project_id, books.book_of_topic(c, project_id, body.topic), books.COMMENT)
        if body.parent and (_comment(c, account, project_id, body.parent)["topic"] != body.topic):
            raise books.NotFound("Der Kommentar gehört zu einem anderen Abschnitt.")
        if c.execute("SELECT 1 FROM comments WHERE id = ?", (body.id,)).fetchone():
            raise books.Conflict("Diesen Kommentar gibt es schon.")
        c.execute("INSERT INTO comments (id, project, topic, parent, text, who, at, anchor) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                  (body.id, project_id, body.topic, body.parent, body.text, account["id"], db.now(), anchor))
        both_ways.new_comment(c, body.id, body.language, body.text)
    return {}


@router.patch("/api/projects/{project_id}/comments/{comment_id}")
def finish_comment(project_id: Id, comment_id: Id, body: CommentDone, account: Account):
    with db.write() as c:
        _comment(c, account, project_id, comment_id)
        c.execute("UPDATE comments SET done = ? WHERE id = ?", (int(body.done), comment_id))
    return {}


@router.delete("/api/projects/{project_id}/comments/{comment_id}")
def delete_comment(project_id: Id, comment_id: Id, account: Account):
    """Nur eigene, und nur solange niemand geantwortet hat."""
    with db.write() as c:
        row = _comment(c, account, project_id, comment_id)
        if row["who"] != account["id"]:
            raise HTTPException(403, "Löschen kann nur, wer den Kommentar geschrieben hat.")
        if c.execute("SELECT 1 FROM comments WHERE parent = ?", (comment_id,)).fetchone():
            raise books.Conflict("Auf diesen Kommentar gibt es schon eine Antwort.")
        c.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    return {}

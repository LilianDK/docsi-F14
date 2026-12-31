"""Anmeldung, eigenes Konto und Verwaltung der Konten."""
from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from pydantic import BaseModel, Field

import auth
import books
import config
import database as db
from api.common import Account, Admin, Animal, Id, Name, Password

router = APIRouter()


def _set_cookie(request: Request, response: Response, token: str) -> None:
    secure = "https" in (request.url.scheme, request.headers.get("x-forwarded-proto", ""))
    response.set_cookie(auth.COOKIE, token, max_age=auth.SESSION_DAYS * 86400, httponly=True, samesite="strict", secure=secure)


class Login(BaseModel):
    name: str = Field(max_length=60)  # Name des Kontos
    password: str = Field(max_length=200)  # eingegebenes Passwort


class Setup(BaseModel):
    code: str = Field(max_length=40)  # Code aus dem Protokoll des Servers, mit dem das erste Konto angelegt wird
    name: Name  # Name des ersten Kontos
    password: Password  # Passwort des ersten Kontos
    animal: Animal = "eule"  # Tier, das als Bild für das Konto steht


@router.get("/api/session")
def session(request: Request, response: Response, token: Annotated[str | None, Cookie(alias=auth.COOKIE)] = None):
    account = auth.account_for(token)
    if not config.LOCAL_ACCOUNT:
        return {"version": config.VERSION, "account": account, "setup": not account and auth.needs_setup()}
    if not account:
        first = auth.needs_setup()
        token = auth.local_session()
        if first:
            books.first_audiences()
        _set_cookie(request, response, token)
        account = auth.account_for(token)
    with db.read() as c:
        people = [dict(r) for r in c.execute("SELECT id, name FROM accounts WHERE active = 1 ORDER BY name")]
    return {"version": config.VERSION, "account": account, "setup": False, "local": people}


class Switch(BaseModel):
    account: str = Field(pattern=r"^[0-9a-f]{32}$")  # Konto, zu dem gewechselt wird


@router.post("/api/local/switch")
def local_switch(body: Switch, _account: Account, request: Request, response: Response):
    """Nur ohne Anmeldung auf dem eigenen Rechner: die App als ein anderes Konto sehen."""
    if not config.LOCAL_ACCOUNT:
        raise HTTPException(404, "Nicht gefunden.")
    _set_cookie(request, response, auth.local_switch(body.account))
    return {}


@router.post("/api/setup")
def setup(body: Setup, request: Request, response: Response):
    token = auth.setup(body.code, body.name, body.password, body.animal)
    books.first_audiences()
    _set_cookie(request, response, token)
    return auth.account_for(token)


@router.post("/api/login")
def login(body: Login, request: Request, response: Response):
    token = auth.login(body.name.strip(), body.password)
    _set_cookie(request, response, token)
    return auth.account_for(token)


@router.post("/api/logout")
def logout(response: Response, token: Annotated[str | None, Cookie(alias=auth.COOKIE)] = None):
    auth.logout(token)
    response.delete_cookie(auth.COOKIE)
    return {}


class Me(BaseModel):
    animal: Animal | None = None  # Tier, das als Bild für das Konto steht
    old_password: str | None = Field(None, max_length=200)  # bisheriges Passwort
    password: Password | None = None  # neues Passwort, None = unverändert


@router.patch("/api/me")
def change_me(body: Me, account: Account, token: Annotated[str | None, Cookie(alias=auth.COOKIE)] = None):
    """Eigenes Tier oder Passwort ändern. Ein neues Passwort meldet alle anderen Geräte ab."""
    if body.password:
        with db.read() as c:
            stored = c.execute("SELECT password FROM accounts WHERE id = ?", (account["id"],)).fetchone()["password"]
        if not auth.check_password(body.old_password or "", stored):
            raise HTTPException(400, "Das bisherige Passwort stimmt nicht.")
    with db.write() as c:
        if body.animal:
            c.execute("UPDATE accounts SET animal = ? WHERE id = ?", (body.animal, account["id"]))
        if body.password:
            c.execute("UPDATE accounts SET password = ? WHERE id = ?", (auth.hash_password(body.password), account["id"]))
            auth.end_other_sessions(c, account["id"], token)
    return auth.account_for(token)


class NewAccount(BaseModel):
    name: Name  # Name des Kontos
    password: Password  # Passwort des Kontos
    admin: bool = False  # darf verwalten


class AccountChange(BaseModel):
    password: Password | None = None  # neues Passwort, None = unverändert
    admin: bool | None = None  # darf verwalten, None = unverändert
    active: bool | None = None  # darf sich anmelden, None = unverändert


@router.get("/api/accounts")
def list_accounts(_admin: Admin):
    with db.read() as c:
        rows = c.execute("SELECT id, name, animal, admin, active FROM accounts ORDER BY active DESC, name")
        return [{**r, "admin": bool(r["admin"]), "active": bool(r["active"])} for r in rows]


@router.post("/api/accounts")
def create_account(body: NewAccount, _admin: Admin):
    hashed = auth.hash_password(body.password)
    with db.write() as c:
        if c.execute("SELECT 1 FROM accounts WHERE name = ?", (body.name,)).fetchone():
            raise HTTPException(409, "Diesen Namen gibt es schon.")
        count = c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
        return {"id": auth.insert_account(c, body.name, hashed, auth.ANIMALS[count % len(auth.ANIMALS)], body.admin)}


@router.patch("/api/accounts/{account_id}")
def change_account(account_id: Id, body: AccountChange, _admin: Admin):
    """Konten werden gesperrt statt gelöscht, damit ihr Name an Texten und Releases stehen bleibt."""
    with db.write() as c:
        if not c.execute("SELECT 1 FROM accounts WHERE id = ?", (account_id,)).fetchone():
            raise HTTPException(404, "Dieses Konto gibt es nicht.")
        if body.password:
            c.execute("UPDATE accounts SET password = ? WHERE id = ?", (auth.hash_password(body.password), account_id))
        for column, value in (("admin", body.admin), ("active", body.active)):
            if value is not None:
                c.execute(f"UPDATE accounts SET {column} = ? WHERE id = ?", (int(value), account_id))
        if body.password or body.active is False:
            c.execute("DELETE FROM sessions WHERE account = ?", (account_id,))
        if not c.execute("SELECT 1 FROM accounts WHERE admin = 1 AND active = 1").fetchone():
            raise HTTPException(409, "Mindestens ein aktives Administrator-Konto muss bleiben.")
    return {}

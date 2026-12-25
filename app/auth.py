"""Anmeldung: Konten, Passwörter und Sitzungen.

Das erste Konto entsteht mit einem Einrichtungscode, den die App beim Start ins Protokoll schreibt.
So kann nicht einfach die erste Person im Netz Administrator werden.
"""
import hashlib
import hmac
import logging
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

import config
import database as db

COOKIE = "docsi_session"
SESSION_DAYS = 14
ANIMALS = ("pinguin", "frosch", "eule", "igel", "wal")
MAX_FAILS, PAUSE = 5, 60      # nach 5 falschen Passwörtern 60 Sekunden Pause für diesen Namen
setup_code = secrets.token_hex(4)

_fails: dict[str, list] = {}
_lock = threading.Lock()


class AuthError(Exception):
    def __init__(self, text: str, status: int = 401):
        super().__init__(text)
        self.status = status


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 15, r=8, p=1, maxmem=64 * 1024 * 1024)


_DUMMY = hash_password(secrets.token_hex(8))


def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def needs_setup() -> bool:
    with db.read() as c:
        return c.execute("SELECT 1 FROM accounts LIMIT 1").fetchone() is None


def announce_setup() -> None:
    if not config.LOCAL_ACCOUNT and needs_setup():
        logging.getLogger("uvicorn.error").warning("Noch kein Konto angelegt. Einrichtungscode: %s. Schneller geht es, wenn Sie an die "
                                                    "Adresse der App /#einrichten-%s anhängen.", setup_code, setup_code)


def setup(code: str, name: str, password: str, animal: str) -> str:
    if not hmac.compare_digest(code.strip().encode(), setup_code.encode()):
        time.sleep(1)
        raise AuthError("Der Einrichtungscode stimmt nicht. Er steht in der Ausgabe, mit der die App gestartet ist, und ändert sich mit jedem Start.")
    hashed = hash_password(password)
    with db.write() as c:
        if c.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
            raise AuthError("Die App ist schon eingerichtet.", 409)
        account = insert_account(c, name, hashed, animal, True)
        return _start_session(c, account)


def local_session() -> str:
    """Ohne Anmeldung, siehe local_mode.py: Sitzung für LOCAL_ACCOUNT. Ein vorhandenes Administrator-Konto wird weiterbenutzt."""
    with db.write() as c:
        row = c.execute("SELECT id FROM accounts WHERE active = 1 AND admin = 1 ORDER BY name != ?, created LIMIT 1", (config.LOCAL_ACCOUNT,)).fetchone()
        return _start_session(c, row["id"] if row else insert_account(c, config.LOCAL_ACCOUNT, hash_password(secrets.token_hex(16)), "eule", True))


def local_switch(account: str) -> str:
    with db.write() as c:
        if not c.execute("SELECT 1 FROM accounts WHERE id = ? AND active = 1", (account,)).fetchone():
            raise AuthError("Dieses Konto gibt es nicht.", 404)
        return _start_session(c, account)


def insert_account(c, name: str, hashed: str, animal: str, admin: bool) -> str:
    account = db.new_id()
    c.execute("INSERT INTO accounts (id, name, password, animal, admin, created) VALUES (?, ?, ?, ?, ?, ?)",
              (account, name, hashed, animal, int(admin), db.now()))
    return account


def _start_session(c, account: str) -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    c.execute("DELETE FROM sessions WHERE expires < ?", (db.now(),))
    c.execute("INSERT INTO sessions VALUES (?, ?, ?)", (_token_hash(token), account, expires.isoformat(timespec="milliseconds")))
    return token


def login(name: str, password: str) -> str:
    key = name.casefold()
    with _lock:
        count, until = _fails.get(key, (0, 0))
        if until > time.monotonic():
            raise AuthError("Zu viele falsche Versuche. Bitte in einer Minute noch einmal.", 429)
    with db.read() as c:
        row = c.execute("SELECT * FROM accounts WHERE name = ? AND active = 1", (name,)).fetchone()
    # Auch ohne Treffer rechnen, sonst verrät die Dauer, welche Namen es gibt
    if not check_password(password, row["password"] if row else _DUMMY) or not row:
        with _lock:
            if len(_fails) > 10_000:
                _fails.clear()
            _fails[key] = (0, time.monotonic() + PAUSE) if count + 1 >= MAX_FAILS else (count + 1, 0)
        raise AuthError("Name oder Passwort stimmt nicht.")
    with _lock:
        _fails.pop(key, None)
    with db.write() as c:
        return _start_session(c, row["id"])


def account_for(token: str | None) -> dict | None:
    if not token:
        return None
    with db.read() as c:
        row = c.execute("SELECT a.id, a.name, a.animal, a.admin FROM sessions s JOIN accounts a ON a.id = s.account "
                        "WHERE s.token = ? AND s.expires > ? AND a.active = 1", (_token_hash(token), db.now())).fetchone()
    return {**row, "admin": bool(row["admin"])} if row else None


def logout(token: str | None) -> None:
    if token:
        with db.write() as c:
            c.execute("DELETE FROM sessions WHERE token = ?", (_token_hash(token),))


def end_other_sessions(c, account: str, token: str | None) -> None:
    """Meldet alle anderen Geräte dieses Kontos ab."""
    c.execute("DELETE FROM sessions WHERE account = ? AND token != ?", (account, _token_hash(token or "")))

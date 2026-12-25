"""Verbindung eines Projekts zu einem Repository bei GitLab (auch auf eigenem Server) oder GitHub.

docsi holt den Stand eines Branches als Archiv, liest ihn und führt nichts aus. Der Zugriffsschlüssel braucht nur Leserechte. Er steht in der
Datenbank und damit in ihren Sicherungen, die Schnittstelle gibt ihn nie wieder heraus, und er geht nur an den eingetragenen Server.
"""
import json
import re
import ssl
from urllib.parse import quote, urlsplit

import httpx

import config

TIMEOUT = 120
MAX_COMMITS = 50


class RepoError(Exception):
    """Der Abruf hat nicht geklappt, die Meldung ist für die Oberfläche."""


def check(url: str) -> str:
    """Adresse eines Repositorys, aufgeräumt. Benutzername und Passwort darin sind nicht erlaubt."""
    url = re.sub(r"(\.git)?/*$", "", url.strip())
    parts = urlsplit(url)
    if parts.scheme not in ("https", "http") or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or parts.path.count("/") < 2:
        raise RepoError("Das ist keine Adresse eines Repositorys. Richtig ist zum Beispiel https://gitlab.example.org/gruppe/projekt.")
    if config.REPO_HOSTS and parts.hostname.lower() not in config.REPO_HOSTS:
        raise RepoError(f"Der Server {parts.hostname} ist nicht freigegeben. Freigegeben sind: {', '.join(config.REPO_HOSTS)} (Einstellung REPO_HOSTS).")
    return url


def guess(url: str) -> str:
    return "github" if (urlsplit(url).hostname or "").lower() == "github.com" else "gitlab"


def _verify():
    if not config.REPO_VERIFY_TLS:
        return False
    return ssl.create_default_context(cafile=config.REPO_CA_FILE) if config.REPO_CA_FILE else True


def _addresses(repo: dict) -> tuple[str, dict]:
    """(Adresse der Schnittstelle für dieses Repository, Kopfzeilen)."""
    parts = urlsplit(repo["url"])
    server, path = f"{parts.scheme}://{parts.netloc}", parts.path.strip("/")
    if repo["kind"] == "github":
        api = "https://api.github.com" if parts.hostname.lower() == "github.com" else f"{server}/api/v3"
        return f"{api}/repos/{quote(path)}", {"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {repo['token']}"} if repo["token"] else {})}
    return f"{server}/api/v4/projects/{quote(path, safe='')}/repository", {"PRIVATE-TOKEN": repo["token"]} if repo["token"] else {}


async def _get(client: httpx.AsyncClient, url: str, headers: dict, most: int) -> bytes:
    """Antwort höchstens most Bytes groß. Weiterleitungen auf einen anderen Server bekommen den Schlüssel nicht."""
    home = urlsplit(url)
    for _ in range(4):
        here = urlsplit(url)
        same = (here.scheme, here.netloc) == (home.scheme, home.netloc)
        async with client.stream("GET", url, headers=headers if same else {}) as answer:
            if answer.is_redirect:
                url = str(answer.url.join(answer.headers.get("location", "")))
                target = urlsplit(url)
                if target.scheme != "https" and target.scheme != home.scheme:
                    raise RepoError("Der Server leitet auf eine unverschlüsselte Adresse weiter. Der Abruf ist abgebrochen.")
                if config.REPO_HOSTS and target.hostname not in config.REPO_HOSTS and not (home.hostname == "api.github.com" and target.hostname == "codeload.github.com"):
                    raise RepoError(f"Der Server leitet auf {target.hostname} weiter, das ist nicht freigegeben (Einstellung REPO_HOSTS).")
                continue
            if answer.status_code in (401, 403):
                raise RepoError("Der Server lehnt den Zugriffsschlüssel ab. Er braucht Leserechte auf das Repository: bei GitLab „read_api“ und mindestens die Rolle Reporter, bei GitHub „Contents: read“.")
            if answer.status_code == 404:
                raise RepoError("Repository oder Branch nicht gefunden. Ohne passenden Zugriffsschlüssel melden GitLab und GitHub das auch bei privaten Repositorys.")
            if answer.status_code != 200:
                raise RepoError(f"Der Server antwortet mit Fehler {answer.status_code}.")
            data = bytearray()
            async for piece in answer.aiter_bytes():
                data += piece
                if len(data) > most:
                    raise RepoError(f"Das Archiv ist größer als {config.MAX_UPLOAD_MB} MB (Einstellung MAX_UPLOAD_MB).")
            return bytes(data)
    raise RepoError("Der Server leitet zu oft weiter.")


async def fetch(repo: dict) -> dict | None:
    """Neuer Stand: {sha, commits, archive}. None, wenn sich seit repo["sha"] nichts geändert hat."""
    api, headers = _addresses(repo)
    branch = quote(repo["branch"], safe="")
    small, large = 5 * 1024 * 1024, config.MAX_UPLOAD_MB * 1024 * 1024
    lab = repo["kind"] == "gitlab"
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, verify=_verify(), follow_redirects=False) as client:
            head = _json(await _get(client, f"{api}/commits/{branch}", headers, small))
            sha = str(head.get("id" if lab else "sha", ""))
            if not re.fullmatch(r"[0-9a-f]{40,64}", sha):
                raise RepoError("Die Antwort ist nicht die eines GitLab- oder GitHub-Servers. Stimmt die Art des Servers?")
            if sha == repo["sha"]:
                return None
            commits = [_commit(head, lab)]
            if repo["sha"]:
                try:
                    way = f"{api}/compare?from={repo['sha']}&to={sha}" if lab else f"{api}/compare/{repo['sha']}...{sha}"
                    commits = [_commit(c, lab) for c in _json(await _get(client, way, headers, large)).get("commits", [])][-MAX_COMMITS:] or commits
                except RepoError:
                    pass   # nach einem Force-Push gibt es den alten Stand nicht mehr. Die Änderungen vergleicht docsi ohnehin selbst
            archive = await _get(client, f"{api}/archive.zip?sha={sha}" if lab else f"{api}/zipball/{sha}", headers, large)
    except httpx.HTTPError as exc:
        why = "Das Zertifikat des Servers ist nicht gültig. Eine eigene Zertifizierungsstelle steht in REPO_CA_FILE." if "CERTIFICATE_VERIFY_FAILED" in str(exc) else f"Der Server ist nicht erreichbar ({type(exc).__name__})."
        raise RepoError(why) from None
    return {"sha": sha, "commits": commits, "archive": archive}


def _json(raw: bytes) -> dict:
    try:
        found = json.loads(raw)
    except ValueError:
        found = None
    if not isinstance(found, dict):
        raise RepoError("Die Antwort ist nicht die eines GitLab- oder GitHub-Servers. Stimmt die Adresse?")
    return found


def _commit(c: dict, lab: bool) -> dict:
    text = c.get("message") if lab else (c.get("commit") or {}).get("message")
    return {"sha": str(c.get("id" if lab else "sha", ""))[:10], "title": str(text or "").strip().split("\n")[0][:200]}

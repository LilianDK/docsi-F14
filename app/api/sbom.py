"""Softwarebestandteile: Datei hochladen, Tabelle lesen, Datei herunterladen."""
from fastapi import APIRouter, File, Response, UploadFile

import database as db
import sbom
from api.common import Account, Id, Key

router = APIRouter()


@router.post("/api/projects/{project_id}/sbom")
def upload_sbom(project_id: Id, account: Account, file: UploadFile = File(...)):
    data = file.file.read(sbom.MAX_BYTES + 1)
    with db.write() as c:
        return sbom.save(c, account, project_id, file.filename or "", data)


@router.get("/api/projects/{project_id}/books/{book}/sbom/{key}")
def get_sbom(project_id: Id, book: Key, key: Id, account: Account):
    with db.read() as c:
        return sbom.table(c, account, project_id, book, key)


@router.get("/api/projects/{project_id}/books/{book}/sbom/{key}/file")
def get_sbom_file(project_id: Id, book: Key, key: Id, account: Account):
    """Genau die hochgeladene Datei, immer als Download."""
    with db.read() as c:
        name, data = sbom.file(c, account, project_id, book, key)
    plain = name.encode("ascii", "replace").decode().replace("?", "_")
    return Response(data, media_type="application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{plain}"', "X-Content-Type-Options": "nosniff"})

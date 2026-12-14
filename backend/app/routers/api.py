"""HTTP routes under /api. Thin: validate input, call a service, shape output."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import importer, metrics, services
from ..deps import current_user, get_db
from ..content import InvalidContent
from ..errors import AppError, Unprocessable
from ..models import User
from ..schemas import (
    ClientErrorReport,
    DocumentCreate,
    DocumentList,
    DocumentOut,
    DocumentUpdate,
    ShareCreate,
    ShareOut,
    ShareResult,
    ShareUpdate,
    UserOut,
)

router = APIRouter(prefix="/api")
log = logging.getLogger("teamdocs.api")
client_log = logging.getLogger("teamdocs.client")


@router.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}
    except Exception:  # pragma: no cover - exercised only when the DB is down
        log.exception("health check failed")
        return JSONResponse(status_code=503, content={"status": "degraded", "database": "unreachable"})


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)):
    return list(db.scalars(select(User).order_by(User.name)))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.get("/documents", response_model=DocumentList)
def list_documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.list_documents(db, user)


@router.post("/documents", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def create_document(body: DocumentCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.create_document(db, user, title=body.title, content=body.content)


@router.post("/documents/import", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def import_document(
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    filename = file.filename or ""
    # Read one byte past the per-type limit so oversize files are detected without reading them whole.
    data = await file.read(importer.limit_for(filename) + 1)
    try:
        importer.check_upload(filename, data)
        doc_json = importer.convert(filename, data)
    except AppError as exc:
        metrics.IMPORTS.labels(outcome=type(exc).__name__).inc()
        log.info("import rejected", extra={"upload_filename": filename[:200], "size": len(data),
                                           "reason": exc.detail})
        raise
    except InvalidContent as exc:
        metrics.IMPORTS.labels(outcome="InvalidContent").inc()
        raise Unprocessable(f"Couldn't convert this file: {exc}") from exc
    metrics.IMPORTS.labels(outcome="ok").inc()
    log.info("import converted", extra={"upload_filename": filename[:200], "size": len(data),
                                        "blocks": len(doc_json["content"])})
    return services.create_document(
        db, user, title=importer.title_from_filename(filename), content=doc_json, source="import"
    )


@router.get("/documents/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.get_document(db, user, doc_id)


@router.patch("/documents/{doc_id}", response_model=DocumentOut)
def update_document(
    doc_id: str, body: DocumentUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return services.update_document(
        db, user, doc_id, title=body.title, content=body.content, version=body.version
    )


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    services.delete_document(db, user, doc_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/documents/{doc_id}/shares", response_model=list[ShareOut])
def list_shares(doc_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.list_shares(db, user, doc_id)


@router.post("/documents/{doc_id}/shares", response_model=ShareResult)
def share_document(
    doc_id: str,
    body: ShareCreate,
    response: Response,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    result = services.share_document(db, user, doc_id, body.email, body.role)
    response.status_code = status.HTTP_201_CREATED if result.created else status.HTTP_200_OK
    return result


@router.patch("/documents/{doc_id}/shares/{target_id}", response_model=ShareOut)
def change_share(
    doc_id: str, target_id: str, body: ShareUpdate,
    user: User = Depends(current_user), db: Session = Depends(get_db),
):
    return services.change_share_role(db, user, doc_id, target_id, body.role)


@router.delete("/documents/{doc_id}/shares/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_share(doc_id: str, target_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    services.revoke_share(db, user, doc_id, target_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/telemetry/client-errors", status_code=status.HTTP_202_ACCEPTED)
def client_error(report: ClientErrorReport):
    """Browsers report uncaught errors here so frontend failures show up in server logs."""
    metrics.CLIENT_ERRORS.inc()
    client_log.warning("client error", extra={"client_message": report.message,
                                              "client_source": report.source, "client_url": report.url,
                                              "client_stack": (report.stack or "")[:2000]})
    return {"accepted": True}

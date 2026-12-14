"""Document and sharing use cases. Routers stay thin; rules live here."""

from __future__ import annotations

import logging

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from . import metrics
from .authz import Permission, require
from .errors import BadRequest, Conflict, NotFound
from .models import Document, RelationTuple, User, utcnow
from .schemas import (
    DEFAULT_TITLE,
    DocumentList,
    DocumentOut,
    DocumentSummary,
    ShareOut,
    ShareResult,
    UserOut,
)

log = logging.getLogger("teamdocs.documents")

EMPTY_DOC = {"type": "doc", "content": [{"type": "paragraph"}]}


# ---------- reads ----------------------------------------------------------

def _owner_map(db: Session, doc_ids: list[str]) -> dict[str, User]:
    if not doc_ids:
        return {}
    rows = db.execute(
        select(RelationTuple.document_id, User)
        .join(User, User.id == RelationTuple.user_id)
        .where(RelationTuple.document_id.in_(doc_ids), RelationTuple.relation == "owner")
    ).all()
    return {doc_id: user for doc_id, user in rows}


def _share_counts(db: Session, doc_ids: list[str]) -> dict[str, int]:
    if not doc_ids:
        return {}
    rows = db.execute(
        select(RelationTuple.document_id, func.count())
        .where(RelationTuple.document_id.in_(doc_ids), RelationTuple.relation != "owner")
        .group_by(RelationTuple.document_id)
    ).all()
    return dict(rows)


def _user_map(db: Session, ids: set[str]) -> dict[str, User]:
    ids.discard(None)  # type: ignore[arg-type]
    if not ids:
        return {}
    return {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids)))}


def _summary(doc: Document, role: str, owner: User, editors: dict[str, User], shares: int) -> dict:
    updated_by = editors.get(doc.updated_by) if doc.updated_by else None
    return {
        "id": doc.id,
        "title": doc.title,
        "owner": UserOut.model_validate(owner),
        "role": role,
        "updated_at": doc.updated_at,
        "created_at": doc.created_at,
        "updated_by": UserOut.model_validate(updated_by) if updated_by else None,
        "shared_with_count": shares,
    }


def list_documents(db: Session, user: User) -> DocumentList:
    rows = db.execute(
        select(Document, RelationTuple.relation)
        .join(RelationTuple, RelationTuple.document_id == Document.id)
        .where(RelationTuple.user_id == user.id)
        .order_by(Document.updated_at.desc())
    ).all()
    ids = [d.id for d, _ in rows]
    owners = _owner_map(db, ids)
    counts = _share_counts(db, ids)
    editors = _user_map(db, {d.updated_by for d, _ in rows if d.updated_by})
    owned, shared = [], []
    for doc, role in rows:
        item = DocumentSummary(**_summary(doc, role, owners[doc.id], editors, counts.get(doc.id, 0)))
        (owned if role == "owner" else shared).append(item)
    return DocumentList(owned=owned, shared=shared)


def get_document(db: Session, user: User, doc_id: str) -> DocumentOut:
    doc, role = require(db, user.id, doc_id, Permission.READ)
    return _document_out(db, doc, role)


def _document_out(db: Session, doc: Document, role: str) -> DocumentOut:
    owner = _owner_map(db, [doc.id])[doc.id]
    editors = _user_map(db, {doc.updated_by} if doc.updated_by else set())
    counts = _share_counts(db, [doc.id])
    return DocumentOut(
        **_summary(doc, role, owner, editors, counts.get(doc.id, 0)),
        content=doc.content,
        version=doc.version,
    )


# ---------- writes ---------------------------------------------------------

def create_document(
    db: Session, user: User, title: str = DEFAULT_TITLE, content: dict | None = None, source: str = "blank"
) -> DocumentOut:
    now = utcnow()
    doc = Document(
        title=title, content=content or EMPTY_DOC, version=1, created_at=now, updated_at=now, updated_by=user.id
    )
    db.add(doc)
    db.flush()
    db.add(RelationTuple(document_id=doc.id, user_id=user.id, relation="owner"))
    db.commit()
    metrics.DOCUMENTS_CREATED.labels(source=source).inc()
    log.info("document created", extra={"document_id": doc.id, "source": source})
    return _document_out(db, doc, "owner")


def update_document(
    db: Session, user: User, doc_id: str, *, title: str | None, content: dict | None, version: int | None
) -> DocumentOut:
    doc, role = require(db, user.id, doc_id, Permission.WRITE)
    now = utcnow()
    if content is not None:
        # Compare-and-swap on version: a stale editor cannot overwrite newer work.
        result = db.execute(
            update(Document)
            .where(Document.id == doc_id, Document.version == version)
            .values(content=content, version=Document.version + 1, updated_at=now, updated_by=user.id)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount == 0:
            db.rollback()
            db.refresh(doc)
            metrics.DOCUMENT_SAVES.labels(outcome="conflict").inc()
            log.warning("save conflict", extra={"document_id": doc_id, "client_version": version,
                                                "server_version": doc.version})
            raise Conflict(
                "This document was changed by someone else since you opened it. "
                "Reload to get the latest version.",
                current_version=doc.version,
            )
        metrics.DOCUMENT_SAVES.labels(outcome="ok").inc()
    if title is not None:
        db.execute(
            update(Document)
            .where(Document.id == doc_id)
            .values(title=title, updated_at=now, updated_by=user.id)
            .execution_options(synchronize_session=False)
        )
    db.commit()
    db.refresh(doc)
    log.info("document updated", extra={"document_id": doc_id, "version": doc.version,
                                        "title_changed": title is not None,
                                        "content_changed": content is not None})
    return _document_out(db, doc, role)


def delete_document(db: Session, user: User, doc_id: str) -> None:
    doc, _ = require(db, user.id, doc_id, Permission.DELETE)
    db.delete(doc)
    db.commit()
    log.info("document deleted", extra={"document_id": doc_id})


# ---------- sharing --------------------------------------------------------

def list_shares(db: Session, user: User, doc_id: str) -> list[ShareOut]:
    require(db, user.id, doc_id, Permission.READ)  # collaborators can see who has access
    rows = db.execute(
        select(RelationTuple, User)
        .join(User, User.id == RelationTuple.user_id)
        .where(RelationTuple.document_id == doc_id)
    ).all()
    order = {"owner": 0, "editor": 1, "viewer": 2}
    rows.sort(key=lambda r: (order[r[0].relation], r[1].name))
    return [ShareOut(user=UserOut.model_validate(u), role=t.relation, created_at=t.created_at) for t, u in rows]


def share_document(db: Session, user: User, doc_id: str, email: str, role: str) -> ShareResult:
    require(db, user.id, doc_id, Permission.SHARE)
    target = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if target is None:
        raise NotFound(f"No TeamDocs user has the email {email}.")
    if target.id == user.id:
        raise BadRequest("You already own this document.")
    existing = db.get(RelationTuple, (doc_id, target.id))
    if existing is not None:
        changed = existing.relation != role
        if changed:
            existing.relation = role
            db.commit()
        metrics.SHARES.labels(action="role_changed" if changed else "duplicate").inc()
        log.info("share exists", extra={"document_id": doc_id, "target_user_id": target.id,
                                        "role": role, "role_changed": changed})
        return ShareResult(user=UserOut.model_validate(target), role=existing.relation,
                           created_at=existing.created_at, created=False)
    tup = RelationTuple(document_id=doc_id, user_id=target.id, relation=role)
    db.add(tup)
    db.commit()
    metrics.SHARES.labels(action="granted").inc()
    log.info("share granted", extra={"document_id": doc_id, "target_user_id": target.id, "role": role})
    return ShareResult(user=UserOut.model_validate(target), role=role, created_at=tup.created_at, created=True)


def change_share_role(db: Session, user: User, doc_id: str, target_id: str, role: str) -> ShareOut:
    require(db, user.id, doc_id, Permission.SHARE)
    tup = db.get(RelationTuple, (doc_id, target_id))
    if tup is None:
        raise NotFound("That person does not have access to this document.")
    if tup.relation == "owner":
        raise BadRequest("The owner's role cannot be changed.")
    tup.relation = role
    db.commit()
    metrics.SHARES.labels(action="role_changed").inc()
    log.info("share role changed", extra={"document_id": doc_id, "target_user_id": target_id, "role": role})
    return ShareOut(user=UserOut.model_validate(tup.user), role=role, created_at=tup.created_at)


def revoke_share(db: Session, user: User, doc_id: str, target_id: str) -> None:
    require(db, user.id, doc_id, Permission.SHARE)
    tup = db.get(RelationTuple, (doc_id, target_id))
    if tup is None:
        raise NotFound("That person does not have access to this document.")
    if tup.relation == "owner":
        raise BadRequest("The owner cannot be removed from their own document.")
    db.delete(tup)
    db.commit()
    metrics.SHARES.labels(action="revoked").inc()
    log.info("share revoked", extra={"document_id": doc_id, "target_user_id": target_id})

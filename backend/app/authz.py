"""Authorization: the single place that decides who may do what to a document.

Relations inherit like Zanzibar userset rewrites: owner ⊃ editor ⊃ viewer.
Every router calls `require()`; nothing else reads relation_tuples for access.
"""

from __future__ import annotations

import logging
from enum import Enum

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import metrics
from .errors import Forbidden, NotFound
from .models import Document, RelationTuple

log = logging.getLogger("teamdocs.authz")

RANK = {"viewer": 1, "editor": 2, "owner": 3}


class Permission(str, Enum):
    READ = "read"
    WRITE = "write"
    SHARE = "share"
    DELETE = "delete"


REQUIRED = {
    Permission.READ: "viewer",
    Permission.WRITE: "editor",
    Permission.SHARE: "owner",
    Permission.DELETE: "owner",
}


def relation_of(db: Session, user_id: str, document_id: str) -> str | None:
    return db.scalar(
        select(RelationTuple.relation).where(
            RelationTuple.document_id == document_id, RelationTuple.user_id == user_id
        )
    )


def allows(relation: str | None, permission: Permission) -> bool:
    return relation is not None and RANK[relation] >= RANK[REQUIRED[permission]]


def require(db: Session, user_id: str, document_id: str, permission: Permission) -> tuple[Document, str]:
    """Return (document, caller's relation) or raise.

    Callers with no relation get 404 rather than 403 so document IDs are not
    leaked. Callers who can see the document but lack the permission get 403.
    """
    doc = db.get(Document, document_id)
    relation = relation_of(db, user_id, document_id) if doc else None
    if doc is None or relation is None:
        metrics.AUTHZ_DENIED.labels(permission=permission.value, reason="no_access").inc()
        log.info("authz denied", extra={"user_id": user_id, "document_id": document_id,
                                        "permission": permission.value, "reason": "no_access"})
        raise NotFound("Document not found or you don't have access to it.")
    if not allows(relation, permission):
        metrics.AUTHZ_DENIED.labels(permission=permission.value, reason="insufficient_role").inc()
        log.info("authz denied", extra={"user_id": user_id, "document_id": document_id,
                                        "permission": permission.value, "reason": "insufficient_role",
                                        "relation": relation})
        raise Forbidden(f"Your role ({relation}) does not allow this action.")
    return doc, relation

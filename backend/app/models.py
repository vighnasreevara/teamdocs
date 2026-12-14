"""ORM models.

Access control follows the relation-tuple idea from Google's Zanzibar paper:
ownership and sharing are both rows of (document, relation, user). A document
therefore cannot exist without an owner tuple, and a duplicate grant is
impossible because (document_id, user_id) is the primary key.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

JsonDoc = JSON().with_variant(JSONB(), "postgresql")

RELATIONS = ("owner", "editor", "viewer")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    color: Mapped[str] = mapped_column(String(7), nullable=False, default="#1a73e8")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="Untitled document")
    content: Mapped[dict] = mapped_column(JsonDoc, nullable=False)
    # Optimistic concurrency: every content save must name the version it was based on.
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    tuples: Mapped[list["RelationTuple"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True
    )


class RelationTuple(Base):
    """document#relation@user"""

    __tablename__ = "relation_tuples"
    __table_args__ = (
        CheckConstraint("relation IN ('owner','editor','viewer')", name="ck_relation_valid"),
        Index("ix_tuples_user_relation", "user_id", "relation"),
    )

    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    relation: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    document: Mapped[Document] = relationship(back_populates="tuples")
    user: Mapped[User] = relationship()

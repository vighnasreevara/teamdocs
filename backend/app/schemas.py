"""Request and response models (Pydantic v2)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from .content import InvalidContent, validate_document
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

DEFAULT_TITLE = "Untitled document"


def _as_utc(value: datetime) -> datetime:
    # SQLite drops tzinfo; Postgres keeps it. Always emit explicit UTC.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


def _clean_title(value: str) -> str:
    value = " ".join(value.split())  # trim + collapse whitespace/newlines
    if not value:
        raise ValueError("Title cannot be empty.")
    if len(value) > 200:
        raise ValueError("Title must be 200 characters or fewer.")
    return value


def validate_doc_json(value: dict) -> dict:
    try:
        return validate_document(value)
    except InvalidContent as exc:
        raise ValueError(str(exc)) from exc


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    email: str
    color: str


class DocumentCreate(BaseModel):
    title: str = DEFAULT_TITLE
    content: dict | None = None

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        return _clean_title(v)

    @field_validator("content")
    @classmethod
    def _content(cls, v: dict | None) -> dict | None:
        return None if v is None else validate_doc_json(v)


class DocumentUpdate(BaseModel):
    title: str | None = None
    content: dict | None = None
    version: int | None = Field(default=None, ge=1)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str | None) -> str | None:
        return None if v is None else _clean_title(v)

    @field_validator("content")
    @classmethod
    def _content(cls, v: dict | None) -> dict | None:
        return None if v is None else validate_doc_json(v)

    @model_validator(mode="after")
    def _rules(self) -> "DocumentUpdate":
        if self.title is None and self.content is None:
            raise ValueError("Nothing to update: send a title and/or content.")
        if self.content is not None and self.version is None:
            raise ValueError("Saving content requires the version you loaded.")
        return self


Role = Literal["owner", "editor", "viewer"]


class DocumentSummary(BaseModel):
    id: str
    title: str
    owner: UserOut
    role: Role
    updated_at: UtcDatetime
    created_at: UtcDatetime
    updated_by: UserOut | None = None
    shared_with_count: int = 0


class DocumentOut(DocumentSummary):
    content: dict
    version: int


class DocumentList(BaseModel):
    owned: list[DocumentSummary]
    shared: list[DocumentSummary]


class ShareCreate(BaseModel):
    email: EmailStr
    role: Literal["editor", "viewer"] = "editor"

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()


class ShareUpdate(BaseModel):
    role: Literal["editor", "viewer"]


class ShareOut(BaseModel):
    user: UserOut
    role: Role
    created_at: UtcDatetime


class ShareResult(ShareOut):
    created: bool


class ClientErrorReport(BaseModel):
    message: str = Field(max_length=2000)
    source: str | None = Field(default=None, max_length=500)
    stack: str | None = Field(default=None, max_length=8000)
    url: str | None = Field(default=None, max_length=500)

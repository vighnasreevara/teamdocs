"""Runtime configuration, read once from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


def _normalize_db_url(url: str) -> str:
    # Hosted Postgres providers hand out postgres:// or postgresql:// URLs.
    # SQLAlchemy needs the driver named explicitly to use psycopg 3.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: _normalize_db_url(
            os.getenv("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'teamdocs.db').as_posix()}")
        )
    )
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    log_format: str = field(default_factory=lambda: os.getenv("LOG_FORMAT", "json"))  # json | text
    static_dir: Path = field(
        default_factory=lambda: Path(os.getenv("STATIC_DIR", str(REPO_DIR / "frontend" / "dist")))
    )
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()
        )
    )
    # Optional bearer token for /metrics. Empty = public (fine locally; set it in production).
    metrics_token: str = field(default_factory=lambda: os.getenv("METRICS_TOKEN", ""))
    seed_demo_users: bool = field(default_factory=lambda: os.getenv("SEED_DEMO_USERS", "true") == "true")

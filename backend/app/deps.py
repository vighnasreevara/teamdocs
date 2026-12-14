"""Request-scoped dependencies: database session and the current (demo) user.

DEMO AUTH: the client sends the chosen seeded user's ID in X-User-Id and the
server trusts it. That identifies the caller for authorization checks, but it
is NOT authentication: anyone can claim any ID. In production this function is
the only thing that changes (OIDC session cookie or JWT); every authorization
check stays the same.
"""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from .errors import Unauthorized
from .models import User
from .observability import user_id_var


def get_db(request: Request) -> Iterator[Session]:
    db: Session = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def current_user(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> User:
    if not x_user_id:
        raise Unauthorized("Sign in to continue (missing X-User-Id header).")
    user = db.get(User, x_user_id.strip())
    if user is None:
        raise Unauthorized("Unknown user. Sign in again.")
    user_id_var.set(user.id)
    return user

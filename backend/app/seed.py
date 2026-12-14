"""Seeded demo users. Fixed IDs keep the demo and tests repeatable."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from .models import User

log = logging.getLogger("teamdocs.seed")

DEMO_USERS = [
    {"id": "00000000-0000-4000-8000-00000000a11c", "name": "Alice Johnson",
     "email": "alice@teamdocs.dev", "color": "#1a73e8"},
    {"id": "00000000-0000-4000-8000-000000000b0b", "name": "Bob Smith",
     "email": "bob@teamdocs.dev", "color": "#e8710a"},
    {"id": "00000000-0000-4000-8000-0000000c4a71", "name": "Charlie Davis",
     "email": "charlie@teamdocs.dev", "color": "#188038"},
]
ALICE, BOB, CHARLIE = (u["id"] for u in DEMO_USERS)


def seed_users(db: Session) -> int:
    created = 0
    for data in DEMO_USERS:
        if db.get(User, data["id"]) is None:
            db.add(User(**data))
            created += 1
    db.commit()
    if created:
        log.info("seeded demo users", extra={"count": created})
    return created

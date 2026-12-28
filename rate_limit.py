"""Small PostgreSQL-backed fixed-window request limiter (no Redis)."""

import time

from fastapi import HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from models import RateLimit


def check_limit(db: Session, scope: str, subject: str, maximum: int, seconds: int):
    now = int(time.time())
    window = now // seconds * seconds
    # Keep the small counter table bounded even if old accounts stop returning.
    db.execute(delete(RateLimit).where(RateLimit.window_start < now - 86400))
    values = {"scope": scope, "subject": subject[:120], "window_start": window, "count": 1}
    updates = {"count": RateLimit.count + 1}
    if db.bind.dialect.name == "postgresql":
        statement = pg_insert(RateLimit).values(**values).on_conflict_do_update(
            constraint="uq_rate_limit_window", set_=updates
        ).returning(RateLimit.count)
    else:
        statement = sqlite_insert(RateLimit).values(**values).on_conflict_do_update(
            index_elements=[RateLimit.scope, RateLimit.subject, RateLimit.window_start], set_=updates
        ).returning(RateLimit.count)
    count = db.execute(statement).scalar_one()
    db.commit()
    if count > maximum:
        retry_after = max(1, window + seconds - now)
        raise HTTPException(
            429,
            "Too many requests. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )


def client_address(request: Request) -> str:
    # Use the socket peer, not an untrusted forwarded header.
    return request.client.host if request.client else "unknown"

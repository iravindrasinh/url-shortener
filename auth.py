"""Password hashing and signed access tokens."""

import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

import database
from models import User

ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30
passwords = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)


def secret():
    value = os.getenv("JWT_SECRET")
    if not value:
        raise RuntimeError("Set JWT_SECRET before using account authentication.")
    return value


def hash_password(value: str) -> str:
    return passwords.hash(value)


def verify_password(value: str, stored: str) -> bool:
    return passwords.verify(value, stored)


def create_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user.id), "iat": now, "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES)},
        secret(),
        algorithm=ALGORITHM,
    )


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(database.get_db),
) -> User:
    if credentials is None:
        raise HTTPException(401, "Sign in required.", headers={"WWW-Authenticate": "Bearer"})
    try:
        data = jwt.decode(credentials.credentials, secret(), algorithms=[ALGORITHM])
        user = db.get(User, int(data["sub"]))
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError, RuntimeError):
        raise HTTPException(401, "Invalid or expired access token.", headers={"WWW-Authenticate": "Bearer"})
    if user is None:
        raise HTTPException(401, "Invalid account.")
    return user

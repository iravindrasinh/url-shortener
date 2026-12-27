"""HTTP routes for creating, managing, and opening short links."""

import secrets
import string
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import auth
import database
from models import Click, URL, User
from schemas import (
    AnalyticsResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    URLRequest,
    URLResponse,
    URLEdit,
)

CODE_ALPHABET = string.ascii_letters + string.digits
FRONTEND_BUILD = Path(__file__).resolve().parent / "frontend" / "dist"
app = FastAPI(title="URL Shortener API", openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

frontend_ready = (FRONTEND_BUILD / "assets").is_dir()
if frontend_ready:
    app.mount("/assets", StaticFiles(directory=FRONTEND_BUILD / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def home():
    index = FRONTEND_BUILD / "index.html"
    if frontend_ready and index.is_file():
        return FileResponse(index)
    return PlainTextResponse(
        "Build the frontend with npm.cmd ci and npm.cmd run build in the frontend folder.",
        status_code=503,
    )


def generate_short_code(length: int = 6) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def url_response(url: URL, request: Request) -> URLResponse:
    return URLResponse(
        original_url=url.original_url,
        short_code=url.short_code,
        short_url=str(request.url_for("redirect_to_original", short_code=url.short_code)),
        expires_at=url.expires_at,
        is_active=url.is_active,
    )


@app.post("/auth/register", response_model=TokenResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(database.get_db)):
    user = User(email=payload.email, password_hash=auth.hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with that email already exists.")
    return TokenResponse(access_token=auth.create_token(user))


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(database.get_db)):
    user = db.query(User).filter_by(email=payload.email).first()
    if user is None or not auth.verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect.")
    return TokenResponse(access_token=auth.create_token(user))


@app.post("/shorten", response_model=URLResponse)
def create_short_url(
    payload: URLRequest,
    request: Request,
    db: Session = Depends(database.get_db),
    user: User = Depends(auth.current_user),
):
    original_url = str(payload.original_url)
    if payload.custom_code:
        if db.query(URL).filter_by(short_code=payload.custom_code).first():
            raise HTTPException(409, "Short code is already in use.")
        url = URL(
            user_id=user.id,
            original_url=original_url,
            short_code=payload.custom_code,
            expires_at=payload.expires_at,
        )
        db.add(url)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Short code is already in use.")
        return url_response(url, request)

    # Reuse this account's link only; another account may own the same target.
    existing = db.query(URL).filter_by(original_url=original_url, user_id=user.id).first()
    if existing:
        return url_response(existing, request)
    for _ in range(5):
        url = URL(user_id=user.id, original_url=original_url, short_code=generate_short_code(), expires_at=payload.expires_at)
        db.add(url)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.query(URL).filter_by(original_url=original_url, user_id=user.id).first():
                return url_response(db.query(URL).filter_by(original_url=original_url, user_id=user.id).first(), request)
        else:
            return url_response(url, request)
    raise HTTPException(503, "Could not create a short link. Try again.")


@app.get("/all", response_model=list[URLResponse])
def get_all_urls(
    request: Request,
    db: Session = Depends(database.get_db),
    user: User = Depends(auth.current_user),
):
    urls = db.query(URL).filter_by(user_id=user.id).order_by(URL.id).all()
    return [url_response(url, request) for url in urls]


@app.patch("/manage/{short_code}", response_model=URLResponse)
def edit_url(
    short_code: str,
    payload: URLEdit,
    request: Request,
    db: Session = Depends(database.get_db),
    user: User = Depends(auth.current_user),
):
    url = db.query(URL).filter_by(short_code=short_code, user_id=user.id).first()
    if url is None:
        raise HTTPException(404, "URL Not Found")
    if payload.original_url is not None:
        url.original_url = str(payload.original_url)
    if "expires_at" in payload.model_fields_set:
        url.expires_at = payload.expires_at
    db.commit()
    return url_response(url, request)


@app.post("/manage/{short_code}/deactivate")
def deactivate_url(
    short_code: str,
    db: Session = Depends(database.get_db),
    user: User = Depends(auth.current_user),
):
    url = db.query(URL).filter_by(short_code=short_code, user_id=user.id).first()
    if url is None:
        raise HTTPException(404, "URL Not Found")
    url.is_active = False
    db.commit()
    return {"message": "URL deactivated"}


@app.get("/analytics/{short_code}", response_model=AnalyticsResponse)
def analytics(
    short_code: str,
    db: Session = Depends(database.get_db),
    user: User = Depends(auth.current_user),
):
    url = db.query(URL).filter_by(short_code=short_code, user_id=user.id).first()
    if url is None:
        raise HTTPException(404, "URL Not Found")
    rows = db.query(Click).filter_by(url_id=url.id).order_by(Click.click_date).all()
    return AnalyticsResponse(
        short_code=short_code,
        total_clicks=sum(row.count for row in rows),
        daily=[{"date": row.click_date.isoformat(), "clicks": row.count} for row in rows],
    )


@app.delete("/delete/{short_code}")
def delete_url(
    short_code: str,
    db: Session = Depends(database.get_db),
    user: User = Depends(auth.current_user),
):
    url = db.query(URL).filter_by(short_code=short_code, user_id=user.id).first()
    if url is None:
        raise HTTPException(404, "URL Not Found")
    db.delete(url)
    db.commit()
    return {"message": "URL deleted successfully"}


@app.get("/{short_code}")
def redirect_to_original(short_code: str, db: Session = Depends(database.get_db)):
    url = db.query(URL).filter_by(short_code=short_code).first()
    if url is None or not url.is_active:
        raise HTTPException(404, "Short URL Not Found")
    expires_at = url.expires_at
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at and expires_at <= datetime.now(timezone.utc):
        raise HTTPException(410, "Short URL has expired.")

    click_date = datetime.now(timezone.utc).date()
    values = {"url_id": url.id, "click_date": click_date, "count": 1}
    updates = {"count": Click.count + 1}
    if db.bind.dialect.name == "postgresql":
        statement = pg_insert(Click).values(**values).on_conflict_do_update(
            constraint="uq_clicks_url_date", set_=updates
        )
    else:
        statement = sqlite_insert(Click).values(**values).on_conflict_do_update(
            index_elements=[Click.url_id, Click.click_date], set_=updates
        )
    db.execute(statement)
    db.commit()
    return RedirectResponse(url=url.original_url)

import secrets
import string
from pathlib import Path
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import database
from models import URL
from schemas import URLRequest, URLResponse, URLEdit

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
        "To open the URL shortener, run npm.cmd ci and npm.cmd run build in the "
        "frontend folder. Then restart FastAPI and refresh this page.",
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


@app.post("/shorten", response_model=URLResponse)
def create_short_url(payload: URLRequest, request: Request, db: Session = Depends(database.get_db)):
    original_url = str(payload.original_url)
    if payload.custom_code:
        existing = db.query(URL).filter_by(short_code=payload.custom_code).first()
        if existing:
            raise HTTPException(status_code=409, detail="Short code is already in use.")
        url = URL(original_url=original_url, short_code=payload.custom_code, expires_at=payload.expires_at)
        db.add(url)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="Short code is already in use.")
        return url_response(url, request)

    existing = db.query(URL).filter_by(original_url=original_url).first()
    if existing:
        return url_response(existing, request)

    for _ in range(5):
        url = URL(original_url=original_url, short_code=generate_short_code(), expires_at=payload.expires_at)
        db.add(url)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = db.query(URL).filter_by(original_url=original_url).first()
            if existing:
                return url_response(existing, request)
        else:
            return url_response(url, request)

    raise HTTPException(status_code=503, detail="Could not create a short link. Try again.")


@app.get("/all", response_model=list[URLResponse])
def get_all_urls(request: Request, db: Session = Depends(database.get_db)):
    return [url_response(url, request) for url in db.query(URL).order_by(URL.id)]


@app.patch("/manage/{short_code}", response_model=URLResponse)
def edit_url(short_code: str, payload: URLEdit, request: Request, db: Session = Depends(database.get_db)):
    url = db.query(URL).filter_by(short_code=short_code).first()
    if url is None:
        raise HTTPException(status_code=404, detail="URL Not Found")
    if payload.original_url is not None:
        url.original_url = str(payload.original_url)
    if "expires_at" in payload.model_fields_set:
        url.expires_at = payload.expires_at
    db.commit()
    return url_response(url, request)


@app.post("/manage/{short_code}/deactivate")
def deactivate_url(short_code: str, db: Session = Depends(database.get_db)):
    url = db.query(URL).filter_by(short_code=short_code).first()
    if url is None:
        raise HTTPException(status_code=404, detail="URL Not Found")
    url.is_active = False
    db.commit()
    return {"message": "URL deactivated"}


@app.get("/{short_code}")
def redirect_to_original(short_code: str, db: Session = Depends(database.get_db)):
    url = db.query(URL).filter_by(short_code=short_code).first()
    if url is None or not url.is_active:
        raise HTTPException(status_code=404, detail="Short URL Not Found")
    expires_at = url.expires_at
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at and expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="Short URL has expired.")
    return RedirectResponse(url=url.original_url)


@app.delete("/delete/{short_code}")
def delete_url(short_code: str, db: Session = Depends(database.get_db)):
    url = db.query(URL).filter_by(short_code=short_code).first()
    if url is None:
        raise HTTPException(status_code=404, detail="URL Not Found")

    db.delete(url)
    db.commit()
    return {"message": "URL deleted Successfully"}

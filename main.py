import secrets
import string
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, declarative_base, sessionmaker


DATABASE_URL = "sqlite:///urls.db"
CODE_ALPHABET = string.ascii_letters + string.digits
FRONTEND_BUILD = Path(__file__).resolve().parent / "frontend" / "dist"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class URL(Base):
    __tablename__ = "urls"

    id = Column(Integer, primary_key=True, index=True)
    original_url = Column(String, unique=True, nullable=False)
    short_code = Column(String, unique=True, index=True, nullable=False)


class URLRequest(BaseModel):
    original_url: HttpUrl


class URLResponse(BaseModel):
    original_url: str
    short_code: str
    short_url: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="URL Shortener API", lifespan=lifespan, openapi_url=None)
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


def get_db():
    with SessionLocal() as db:
        yield db


def generate_short_code(length: int = 6) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def url_response(url: URL, request: Request) -> URLResponse:
    return URLResponse(
        original_url=url.original_url,
        short_code=url.short_code,
        short_url=str(request.url_for("redirect_to_original", short_code=url.short_code)),
    )


@app.post("/shorten", response_model=URLResponse)
def create_short_url(payload: URLRequest, request: Request, db: Session = Depends(get_db)):
    original_url = str(payload.original_url)
    matching_urls = db.query(URL).filter_by(original_url=original_url)
    existing = matching_urls.first()
    if existing:
        return url_response(existing, request)

    for _ in range(5):
        url = URL(original_url=original_url, short_code=generate_short_code())
        db.add(url)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            # Reuse a URL saved by another request, or try a new code.
            existing = matching_urls.first()
            if existing:
                return url_response(existing, request)
        else:
            return url_response(url, request)

    raise HTTPException(status_code=503, detail="Could not create a short link. Try again.")


@app.get("/all", response_model=list[URLResponse])
def get_all_urls(request: Request, db: Session = Depends(get_db)):
    return [url_response(url, request) for url in db.query(URL).order_by(URL.id)]


@app.get("/{short_code}")
def redirect_to_original(short_code: str, db: Session = Depends(get_db)):
    url = db.query(URL).filter_by(short_code=short_code).first()
    if url is None:
        raise HTTPException(status_code=404, detail="Short URL Not Found")
    return RedirectResponse(url=url.original_url)


@app.delete("/delete/{short_code}")
def delete_url(short_code: str, db: Session = Depends(get_db)):
    url = db.query(URL).filter_by(short_code=short_code).first()
    if url is None:
        raise HTTPException(status_code=404, detail="URL Not Found")

    db.delete(url)
    db.commit()
    return {"message": "URL deleted Successfully"}

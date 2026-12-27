"""PostgreSQL connection and one SQLAlchemy session per request."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy import event

# The original Windows checkout already uses .env as its virtual environment.
load_dotenv(Path(__file__).with_name(".env.local"), interpolate=False)


def postgres_url(value: str):
    url = make_url(value)
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise ValueError("DATABASE_URL must be a PostgreSQL connection URL.")
    return url


DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://localhost/url_shortener")
engine = create_engine(postgres_url(DATABASE_URL), pool_pre_ping=True)

if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_db():
    with Session(engine) as db:
        yield db

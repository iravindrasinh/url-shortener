"""Database connection and one SQLAlchemy session per request."""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

DATABASE_URL = "sqlite:///urls.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


def get_db():
    with Session(engine) as db:
        yield db

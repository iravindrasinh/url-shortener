"""Tables persisted by URL Shortener."""

from sqlalchemy import Column, Identity, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class URL(Base):
    __tablename__ = "urls"

    id = Column(Integer, Identity(), primary_key=True)
    original_url = Column(String, unique=True, nullable=False)
    short_code = Column(String, unique=True, index=True, nullable=False)

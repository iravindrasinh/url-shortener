"""Tables persisted by URL Shortener."""

from sqlalchemy import Boolean, Column, DateTime, Identity, Integer, String, text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class URL(Base):
    __tablename__ = "urls"

    id = Column(Integer, Identity(), primary_key=True)
    original_url = Column(String, unique=True, nullable=False)
    short_code = Column(String, unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, server_default=text("true"))

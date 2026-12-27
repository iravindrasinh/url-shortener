"""Tables persisted by URL Shortener."""

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Identity, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class URL(Base):
    __tablename__ = "urls"
    __table_args__ = (UniqueConstraint("user_id", "original_url", name="uq_urls_user_original"),)

    id = Column(Integer, Identity(), primary_key=True)
    original_url = Column(String, nullable=False)
    short_code = Column(String, unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, server_default=text("true"))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, Identity(), primary_key=True)
    email = Column(String(254), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)


class Click(Base):
    __tablename__ = "clicks"
    __table_args__ = (UniqueConstraint("url_id", "click_date", name="uq_clicks_url_date"),)

    id = Column(Integer, Identity(), primary_key=True)
    url_id = Column(Integer, ForeignKey("urls.id", ondelete="CASCADE"), nullable=False)
    click_date = Column(Date, nullable=False)
    count = Column(Integer, nullable=False, server_default=text("0"))

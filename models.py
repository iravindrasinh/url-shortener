"""Tables persisted by URL Shortener."""

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Identity, Integer, String, Table, UniqueConstraint, text
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

url_tags = Table(
    "url_tags",
    Base.metadata,
    Column("url_id", ForeignKey("urls.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class URL(Base):
    __tablename__ = "urls"
    __table_args__ = (UniqueConstraint("user_id", "original_url", name="uq_urls_user_original"),)

    id = Column(Integer, Identity(), primary_key=True)
    original_url = Column(String, nullable=False)
    short_code = Column(String, unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, server_default=text("true"))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    folder_id = Column(Integer, ForeignKey("folders.id", ondelete="SET NULL"), nullable=True, index=True)
    folder = relationship("Folder")
    tags = relationship("Tag", secondary=url_tags, lazy="selectin")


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


class Folder(Base):
    __tablename__ = "folders"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_folders_user_name"),)

    id = Column(Integer, Identity(), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(60), nullable=False)


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_tags_user_name"),)

    id = Column(Integer, Identity(), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(40), nullable=False)


class RateLimit(Base):
    __tablename__ = "rate_limits"
    __table_args__ = (UniqueConstraint("scope", "subject", "window_start", name="uq_rate_limit_window"),)

    id = Column(Integer, Identity(), primary_key=True)
    scope = Column(String(30), nullable=False)
    subject = Column(String(120), nullable=False)
    window_start = Column(Integer, nullable=False, index=True)
    count = Column(Integer, nullable=False, server_default=text("0"))

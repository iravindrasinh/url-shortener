"""Request validation and the public short-link response."""

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class URLRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_url: HttpUrl
    custom_code: str | None = Field(default=None, min_length=3, max_length=32)
    expires_at: datetime | None = None

    @field_validator("custom_code")
    @classmethod
    def validate_custom_code(cls, value):
        if value is not None and not value.isalnum():
            raise ValueError("Custom codes can contain letters and numbers only.")
        return value

    @field_validator("expires_at")
    @classmethod
    def validate_expiration(cls, value):
        if value is not None:
            if value.tzinfo is None:
                raise ValueError("Expiration must include a timezone.")
            value = value.astimezone(timezone.utc)
            if value <= datetime.now(timezone.utc):
                raise ValueError("Expiration must be in the future.")
        return value


class URLEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_url: HttpUrl | None = None
    expires_at: datetime | None = None

    @field_validator("expires_at")
    @classmethod
    def validate_expiration(cls, value):
        if value is not None:
            if value.tzinfo is None:
                raise ValueError("Expiration must include a timezone.")
            value = value.astimezone(timezone.utc)
            if value <= datetime.now(timezone.utc):
                raise ValueError("Expiration must be in the future.")
        return value


class URLResponse(BaseModel):
    original_url: str
    short_code: str
    short_url: str
    expires_at: datetime | None = None
    is_active: bool

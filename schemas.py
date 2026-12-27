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


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value = value.strip().lower()
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return value


class LoginRequest(RegisterRequest):
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ClickDay(BaseModel):
    date: str
    clicks: int


class AnalyticsResponse(BaseModel):
    short_code: str
    total_clicks: int
    daily: list[ClickDay]

"""Request validation and the public short-link response."""

from pydantic import BaseModel, HttpUrl


class URLRequest(BaseModel):
    original_url: HttpUrl


class URLResponse(BaseModel):
    original_url: str
    short_code: str
    short_url: str

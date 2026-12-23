"""Check the existing API without opening the user's urls.db."""

import unittest
from contextlib import contextmanager
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import database
from main import app
from models import Base


@contextmanager
def isolated_client():
    # Share the same in-memory database across FastAPI's worker threads.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    try:
        Base.metadata.create_all(engine)
        with patch.object(database, "engine", engine):
            with TestClient(app, follow_redirects=False) as client:
                yield client
    finally:
        engine.dispose()


class LinkTests(unittest.TestCase):
    def test_shorten_reuse_redirect_and_delete(self):
        with isolated_client() as client:
            response = client.post("/shorten", json={"original_url": "https://example.com"})
            self.assertEqual(response.status_code, 200)
            link = response.json()
            code = link["short_code"]
            self.assertRegex(code, r"^[a-zA-Z0-9]{6}$")
            self.assertEqual(link, {
                "original_url": "https://example.com/",
                "short_code": code,
                "short_url": f"http://testserver/{code}",
            })

            repeat = client.post("/shorten", json={"original_url": "https://example.com/"})
            self.assertEqual(repeat.json(), link)
            self.assertEqual(client.get("/all").json(), [link])
            redirect = client.get(f"/{code}")
            self.assertEqual(redirect.status_code, 307)
            self.assertEqual(redirect.headers["location"], link["original_url"])

            self.assertEqual(client.delete(f"/delete/{code}").status_code, 200)
            self.assertEqual(client.get(f"/{code}").status_code, 404)
            self.assertEqual(client.delete(f"/delete/{code}").status_code, 404)
            self.assertEqual(client.get("/all").json(), [])

    def test_rejects_invalid_urls(self):
        with isolated_client() as client:
            response = client.post("/shorten", json={"original_url": "invalid"})
            self.assertEqual(response.status_code, 422)
            self.assertEqual(client.get("/all").json(), [])

    def test_code_collision_preserves_both_links_in_creation_order(self):
        with isolated_client() as client:
            with patch("main.generate_short_code", side_effect=["first1", "first1", "next22"]):
                client.post("/shorten", json={"original_url": "https://example.com/a"})
                client.post("/shorten", json={"original_url": "https://example.com/b"})
            links = client.get("/all").json()
            self.assertEqual([link["short_code"] for link in links], ["first1", "next22"])

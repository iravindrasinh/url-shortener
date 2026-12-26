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
                "expires_at": None,
                "is_active": True,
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

    def test_custom_code_expiration_edit_and_deactivation(self):
        from datetime import datetime, timedelta, timezone

        with isolated_client() as client:
            future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            response = client.post("/shorten", json={
                "original_url": "https://example.com/old",
                "custom_code": "myLink7",
                "expires_at": future,
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["short_code"], "myLink7")
            self.assertTrue(response.json()["is_active"])
            self.assertEqual(client.get("/myLink7").status_code, 307)
            self.assertEqual(client.post("/shorten", json={
                "original_url": "https://elsewhere.example", "custom_code": "myLink7"
            }).status_code, 409)

            edited = client.patch("/manage/myLink7", json={
                "original_url": "https://example.com/new", "expires_at": None
            })
            self.assertEqual(edited.status_code, 200)
            self.assertIsNone(edited.json()["expires_at"])
            self.assertEqual(client.get("/myLink7").headers["location"], "https://example.com/new")

            self.assertEqual(client.post("/manage/myLink7/deactivate").status_code, 200)
            self.assertEqual(client.get("/myLink7").status_code, 404)

    def test_expired_and_invalid_custom_links(self):
        from datetime import datetime, timedelta, timezone

        with isolated_client() as client:
            self.assertEqual(client.post("/shorten", json={
                "original_url": "https://example.com", "custom_code": "bad-code"
            }).status_code, 422)
            past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
            self.assertEqual(client.post("/shorten", json={
                "original_url": "https://example.com", "expires_at": past
            }).status_code, 422)
            future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            created = client.post("/shorten", json={
                "original_url": "https://example.com/expired",
                "custom_code": "gone123",
                "expires_at": future,
            })
            self.assertEqual(created.status_code, 200)
            from models import URL
            from unittest.mock import patch

            # Exercise redirect expiry against a fixed clock without waiting.
            class FutureClock:
                @staticmethod
                def now(_timezone=None):
                    return datetime.now(timezone.utc) + timedelta(days=2)

            with patch("main.datetime", FutureClock):
                self.assertEqual(client.get("/gone123").status_code, 410)

    def test_code_collision_preserves_both_links_in_creation_order(self):
        with isolated_client() as client:
            with patch("main.generate_short_code", side_effect=["first1", "first1", "next22"]):
                client.post("/shorten", json={"original_url": "https://example.com/a"})
                client.post("/shorten", json={"original_url": "https://example.com/b"})
            links = client.get("/all").json()
            self.assertEqual([link["short_code"] for link in links], ["first1", "next22"])

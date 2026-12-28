"""API checks against a fresh in-memory database."""

import os
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import database
from main import app
from models import Base

TEST_SECRET = "local-tests-only-secret-with-at-least-32-characters"


@contextmanager
def isolated_client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    try:
        Base.metadata.create_all(engine)
        with patch.object(database, "engine", engine), patch.dict(os.environ, {"JWT_SECRET": TEST_SECRET}):
            with TestClient(app, follow_redirects=False) as client:
                yield client
    finally:
        engine.dispose()


def account(client, email="one@example.com"):
    response = client.post("/auth/register", json={"email": email, "password": "correct-horse-battery"})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


class LinkTests(unittest.TestCase):
    def test_account_required_and_login(self):
        with isolated_client() as client:
            self.assertEqual(client.post("/shorten", json={"original_url": "https://example.com"}).status_code, 401)
            headers = account(client)
            login = client.post("/auth/login", json={"email": "ONE@example.com", "password": "correct-horse-battery"})
            self.assertEqual(login.status_code, 200)
            self.assertEqual(client.post("/auth/register", json={"email": "one@example.com", "password": "correct-horse-battery"}).status_code, 409)
            self.assertEqual(client.post("/auth/login", json={"email": "one@example.com", "password": "wrong-password"}).status_code, 401)
            self.assertEqual(client.get("/all", headers=headers).status_code, 200)

    def test_owner_can_create_redirect_analytics_edit_and_delete(self):
        with isolated_client() as client:
            headers = account(client)
            response = client.post("/shorten", headers=headers, json={"original_url": "https://example.com", "custom_code": "myLink7"})
            self.assertEqual(response.status_code, 200, response.text)
            link = response.json()
            self.assertEqual(client.post("/shorten", headers=headers, json={"original_url": "https://example.com/"}).json(), link)
            self.assertEqual(client.get(f"/{link['short_code']}").status_code, 307)
            analytics = client.get(f"/analytics/{link['short_code']}", headers=headers)
            self.assertEqual(analytics.status_code, 200)
            self.assertEqual(analytics.json()["total_clicks"], 1)
            self.assertEqual(analytics.json()["daily"][0]["clicks"], 1)
            edited = client.patch(f"/manage/{link['short_code']}", headers=headers, json={"original_url": "https://example.com/new", "expires_at": None})
            self.assertEqual(edited.status_code, 200)
            self.assertEqual(edited.json()["original_url"], "https://example.com/new")
            self.assertEqual(client.delete(f"/delete/{link['short_code']}", headers=headers).status_code, 200)
            self.assertEqual(client.get(f"/{link['short_code']}").status_code, 404)
            self.assertEqual(client.get("/all", headers=headers).json(), [])

    def test_other_account_cannot_manage_or_see_link(self):
        with isolated_client() as client:
            owner = account(client, "owner@example.com")
            other = account(client, "other@example.com")
            link = client.post("/shorten", headers=owner, json={"original_url": "https://example.com", "custom_code": "owned123"}).json()
            self.assertEqual(client.get("/all", headers=other).json(), [])
            self.assertEqual(client.patch("/manage/owned123", headers=other, json={"original_url": "https://evil.example"}).status_code, 404)
            self.assertEqual(client.post("/manage/owned123/deactivate", headers=other).status_code, 404)
            self.assertEqual(client.get("/analytics/owned123", headers=other).status_code, 404)
            self.assertEqual(client.delete("/delete/owned123", headers=other).status_code, 404)
            self.assertEqual(client.get(f"/{link['short_code']}").status_code, 307)

    def test_same_destination_can_belong_to_two_accounts(self):
        with isolated_client() as client:
            first = account(client, "first@example.com")
            second = account(client, "second@example.com")
            a = client.post("/shorten", headers=first, json={"original_url": "https://example.com"}).json()
            b = client.post("/shorten", headers=second, json={"original_url": "https://example.com"}).json()
            self.assertNotEqual(a["short_code"], b["short_code"])

    def test_folders_tags_search_filters_and_qr(self):
        with isolated_client() as client:
            owner = account(client, "organize@example.com")
            other = account(client, "separate@example.com")
            first = client.post("/shorten", headers=owner, json={
                "original_url": "https://example.com/launch", "custom_code": "launch1",
                "folder": "Campaigns", "tags": ["News", "Work"],
            })
            self.assertEqual(first.status_code, 200, first.text)
            client.post("/shorten", headers=owner, json={
                "original_url": "https://example.com/notes", "custom_code": "notes22", "folder": "Personal", "tags": ["work"],
            })
            client.post("/shorten", headers=other, json={
                "original_url": "https://example.com/private", "custom_code": "private1", "folder": "Campaigns", "tags": ["news"],
            })
            self.assertEqual([row["short_code"] for row in client.get("/all?folder=Campaigns&tag=news", headers=owner).json()], ["launch1"])
            self.assertEqual([row["short_code"] for row in client.get("/all?search=notes", headers=owner).json()], ["notes22"])
            self.assertEqual(client.get("/folders", headers=owner).json(), ["Campaigns", "Personal"])
            self.assertEqual(client.get("/tags", headers=owner).json(), ["news", "work"])
            self.assertEqual(client.get("/folders", headers=other).json(), ["Campaigns"])
            qr = client.get("/qr/launch1.png", headers=owner)
            self.assertEqual(qr.status_code, 200)
            self.assertEqual(qr.headers["content-type"], "image/png")
            self.assertTrue(qr.content.startswith(b"\x89PNG"))
            self.assertEqual(client.get("/qr/launch1.png", headers=other).status_code, 404)

    def test_auth_rate_limit_returns_retry_after(self):
        with isolated_client() as client:
            headers = account(client, "limited@example.com")
            self.assertTrue(headers["Authorization"].startswith("Bearer "))
            for _ in range(9):
                response = client.post("/auth/login", json={"email": "limited@example.com", "password": "correct-horse-battery"})
                self.assertEqual(response.status_code, 200)
            limited = client.post("/auth/login", json={"email": "limited@example.com", "password": "correct-horse-battery"})
            self.assertEqual(limited.status_code, 429)
            self.assertGreater(int(limited.headers["retry-after"]), 0)

    def test_expiration_and_deactivation_do_not_count_clicks(self):
        with isolated_client() as client:
            headers = account(client)
            future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            link = client.post("/shorten", headers=headers, json={"original_url": "https://example.com", "custom_code": "expire1", "expires_at": future}).json()
            self.assertEqual(client.post("/manage/expire1/deactivate", headers=headers).status_code, 200)
            self.assertEqual(client.get("/expire1").status_code, 404)
            self.assertEqual(client.get("/analytics/expire1", headers=headers).json()["total_clicks"], 0)
            past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
            self.assertEqual(client.post("/shorten", headers=headers, json={"original_url": "https://example.com/a", "expires_at": past}).status_code, 422)

    def test_invalid_urls_and_custom_codes(self):
        with isolated_client() as client:
            headers = account(client)
            self.assertEqual(client.post("/shorten", headers=headers, json={"original_url": "invalid"}).status_code, 422)
            self.assertEqual(client.post("/shorten", headers=headers, json={"original_url": "https://example.com", "custom_code": "bad-code"}).status_code, 422)

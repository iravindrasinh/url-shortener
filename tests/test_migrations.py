"""Opt-in PostgreSQL checks in a new, isolated schema for each run."""

import os
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateSchema, DropSchema

import database
from main import app
from models import URL
from scripts.import_sqlite import import_links


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL for PostgreSQL")
class MigrationTests(unittest.TestCase):
    def setUp(self):
        schema = "test_urls_" + uuid4().hex
        url = database.postgres_url(os.environ["TEST_DATABASE_URL"])
        admin = create_engine(url)
        self.addCleanup(admin.dispose)
        with admin.begin() as conn:
            conn.execute(CreateSchema(schema))

        def remove_schema():
            with admin.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))

        self.addCleanup(remove_schema)
        self.engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
        self.addCleanup(self.engine.dispose)
        with self.engine.connect() as conn:
            self.assertEqual(conn.scalar(text("SELECT current_schema()")), schema)
        engine_patch = patch.object(database, "engine", self.engine)
        engine_patch.start()
        self.addCleanup(engine_patch.stop)
        self.config = Config("alembic.ini")
        command.upgrade(self.config, "head")
        self.env_patch = patch.dict(os.environ, {"JWT_SECRET": "migration-tests-only-secret-with-32-characters"})
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "legacy.db"
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("CREATE TABLE urls (id INTEGER, original_url TEXT, short_code TEXT)")
            db.execute("INSERT INTO urls VALUES (17, 'https://example.org/old', 'legacy')")
            db.commit()

    def test_import_redirect_identity_and_rollback(self):
        self.assertEqual(import_links(self.source, self.engine), 1)
        with self.assertRaisesRegex(ValueError, "already contains"):
            import_links(self.source, self.engine)
        with TestClient(app, follow_redirects=False) as client:
            response = client.get("/legacy")
            self.assertEqual(response.status_code, 307)
            self.assertEqual(response.headers["location"], "https://example.org/old")
            token = client.post("/auth/register", json={
                "email": "migration@example.org", "password": "migration-test-password"
            }).json()["access_token"]
            created = client.post(
                "/shorten",
                headers={"Authorization": f"Bearer {token}"},
                json={"original_url": "https://example.org/new"},
            )
            self.assertEqual(created.status_code, 200)
            code = created.json()["short_code"]
            self.assertEqual(client.get(f"/{code}").status_code, 307)
            self.assertEqual(client.get(f"/{code}").status_code, 307)
            totals = client.get(f"/analytics/{code}", headers={"Authorization": f"Bearer {token}"})
            self.assertEqual(totals.json()["total_clicks"], 2)
        with self.engine.connect() as conn:
            ids = conn.scalars(select(URL.id).order_by(URL.id)).all()
            self.assertEqual(ids, [17, 18])
        command.downgrade(self.config, "base")
        self.assertFalse(inspect(self.engine).has_table("urls"))

    def test_conflicting_rows_leave_no_partial_import(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("INSERT INTO urls VALUES (22, 'https://example.org/conflict', 'legacy')")
            db.commit()
        with self.assertRaises(IntegrityError):
            import_links(self.source, self.engine)
        with self.engine.connect() as conn:
            self.assertEqual(conn.execute(select(URL.id)).all(), [])

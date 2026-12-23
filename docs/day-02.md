# Day 2 — PostgreSQL and Alembic

The app now uses PostgreSQL. The original `urls.db` is only a source for a one-time import. Keep that file and an independent backup until you have verified the switch.

## Run an already configured Windows checkout

From the project root, run `.\start.cmd` and open [URL Shortener](http://127.0.0.1:8000/). If the server is already running, just open that address. Stop Uvicorn with Ctrl+C.

The launcher recognizes the original `.env` virtual environment and the newer `.venv` convention. It checks that the Alembic revision is current before starting the API. On a Windows machine with the optional project-local cluster at `%LOCALAPPDATA%\URLShortener\postgres`, the launcher can restart that cluster when `.env.local` points to `127.0.0.1:55433/url_shortener`. It never initializes a new cluster or changes a system service. With any other PostgreSQL setup, start the database separately.

## What changed

| File | Responsibility |
| --- | --- |
| [database.py](../database.py) | Read `DATABASE_URL` and create a SQLAlchemy engine using Psycopg 3. Check pooled connections before use. |
| [models.py](../models.py) | Declare the columns and constraints expected by the application. |
| [main.py](../main.py) | Keep existing endpoints. Schema creation has moved out of FastAPI startup. |
| [alembic.ini](../alembic.ini) and [migrations/env.py](../migrations/env.py) | Run migrations using the app's database settings. Compare revisions with the SQLAlchemy model. |
| [0001_create_urls.py](../migrations/versions/0001_create_urls.py) | Create the table, identity primary key, unique destination and unique short-code index. |
| [scripts/import_sqlite.py](../scripts/import_sqlite.py) | Read a SQLite file in read-only mode. Copy the rows and verify their values inside a PostgreSQL transaction. |
| [tests/test_links.py](../tests/test_links.py) and [tests/test_migrations.py](../tests/test_migrations.py) | Cover API behavior and run optional PostgreSQL checks in temporary schemas. |

**Why Alembic?** The model describes what a row looks like now. Each Alembic revision records how to change an existing database to reach the next version. The database tracks its applied revision in `alembic_version`. Every environment can run the same steps.

**Why reset the identity counter?** The importer preserves IDs, including gaps. If the highest imported ID is 17, the next insert needs ID 18. PostgreSQL does not automatically advance an identity sequence when an insert supplies its own ID. The importer explicitly restarts it at the next value.

**Why three indexes?** The primary key covers ID lookup and ordering. Uniqueness on `original_url` supports repeat submissions. The unique index on `short_code` supports redirects and deletions. Adding another index on the primary key would consume space and add write overhead.

## Fresh checkout or a different computer

Use Python 3.10 or 3.11, Node.js 24 and a running PostgreSQL server. The bootstrap commands below are for a new checkout. On this laptop use `$python = '.\.env\Scripts\python.exe'` instead of creating another virtual environment.

```powershell
py -3.10 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements-dev.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

Create an empty database for the app. For example, in an administrator's `psql` session on a fresh PostgreSQL installation, run the following once. The password prompt keeps your password out of the SQL history.

```text
CREATE ROLE url_app LOGIN;
\password url_app
CREATE DATABASE url_shortener OWNER url_app;
CREATE DATABASE url_shortener_rehearsal OWNER url_app;
```

Copy [.env.example](../.env.example) to `.env.local` only if you have no local configuration yet. Set your actual host, port, database and role. Use a PostgreSQL password file or put a URL-encoded password in the local connection string. Keep passwords, local configuration, backup files and database directories outside version control. A terminal's `DATABASE_URL` overrides the local file.

For an empty application with no old links, run the following and skip the import.

```powershell
& $python -m alembic upgrade head
& $python -m alembic current --check-heads
& $python -m alembic check
& $python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

## One-time migration from Day 1

**Skip these steps if the existing links were already migrated.** Stop the old application and keep it stopped until cutover. Make a separate backup first. Use a new backup filename each time.

```powershell
$backup = Join-Path $env:LOCALAPPDATA ("urls-{0}.db" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
& $python -c "import sqlite3,sys; src=sqlite3.connect('file:urls.db?mode=ro',uri=True); dst=sqlite3.connect(sys.argv[1]); src.backup(dst); print(dst.execute('PRAGMA integrity_check').fetchone()); dst.close(); src.close()" $backup
```

Confirm the check says `ok`. Use a separate empty rehearsal database first. In a new terminal with the project root open, set `$python` and `$backup` to your interpreter and backup path. The example port is 5432 for a standard server. Use 55433 for the optional project-local cluster.

```powershell
$env:DATABASE_URL = 'postgresql+psycopg://url_app@127.0.0.1:5432/url_shortener_rehearsal'
& $python -m alembic upgrade head
& $python -m scripts.import_sqlite $backup
& $python -m alembic current --check-heads
& $python -m alembic check
```

The importer reads the Day 1 table into memory. Keep it for small, offline migrations. It locks the target briefly, refuses existing rows, compares every ID, destination and code, and rolls back the whole transaction if an insert or comparison fails. It never edits SQLite.

1. Run the app against rehearsal. Check an old link with redirects disabled, including its HTTP 307 status and Location header. Create a new test link and check that its ID exceeds every imported ID. Stop the rehearsal app.
2. **Only on an expendable rehearsal database**, `alembic downgrade base` removes the baseline table and its data. Confirm the database name first. Reapply `upgrade head` and import again. The PostgreSQL tests below rehearse this in isolated schemas.
3. In a fresh terminal with the real target configured, run `upgrade head`, the importer and both Alembic checks against the empty target. Verify the old link again before allowing writes.
4. If the switch fails before new writes, stop the new server and resume the Day 1 version with its untouched SQLite file. After any new writes, back up PostgreSQL and reconcile those links first. Never downgrade the active database to recover data.

## Verify the changes

The three API tests use a temporary in-memory SQLite database. The two PostgreSQL tests require a test role with permission to create schemas in a dedicated rehearsal database. Each test uses a fresh schema, then removes only that schema. Never set `TEST_DATABASE_URL` to a live database.

```powershell
$python = '.\.env\Scripts\python.exe'
$env:TEST_DATABASE_URL = 'postgresql+psycopg://url_app@127.0.0.1:55433/url_shortener_rehearsal'
& $python -m unittest discover -s tests -v
& $python -m alembic current --check-heads
& $python -m alembic check
```

Expect five passes when the test database is configured. Otherwise the two integration tests are skipped. For review, confirm `0001 (head)`, no pending model changes, and no secrets or backups in `git status --short`.

## Commit after review

```powershell
git add -- .env.example .gitignore alembic.ini database.py main.py models.py requirements.txt start.cmd migrations/env.py migrations/script.py.mako migrations/versions/0001_create_urls.py scripts/import_sqlite.py tests/test_links.py tests/test_migrations.py docs/day-02.md docs/upgrade-plan.md
git diff --cached --check
git diff --cached --stat
git commit -m "feat: migrate existing short links to PostgreSQL with Alembic"
```

Keep the application local until authenticated management and security checks are in place.

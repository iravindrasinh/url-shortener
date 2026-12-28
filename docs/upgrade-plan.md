# URL Shortener upgrade plan

Start from commit `cdd76c5`. Keep the existing FastAPI entry point, SQLAlchemy models and React/Vite interface. Budget 60–120 minutes per session, including a short review. The goal is a small deployable application. Advanced dashboards, a custom domain and a multi-region deployment are outside the ten sessions.

## Audit before Day 1

The original backend lives in `main.py`. It validates HTTP(S) addresses with Pydantic, normalizes them, reuses the same short code for repeated destinations and retries up to five generated codes on a uniqueness conflict. The stored fields are `id`, `original_url` and `short_code`.

The existing database is **SQLite** at `sqlite:///urls.db`. Run the app from the repository root so it finds the right file. The database is ignored by Git. No PostgreSQL connection, migrations, backend dependency list, tests, Docker files or CI workflow were tracked at the starting commit.

| Existing route | Behavior to preserve |
| --- | --- |
| `GET /` and `/assets/*` | Serve the Vite build. The home page gives build instructions with HTTP 503 if it is missing. |
| `POST /shorten` | Accept `original_url`. Return `original_url`, `short_code` and `short_url`. Invalid input returns 422. |
| `GET /all` | Return links in creation order. React reverses them to show the newest first. |
| `GET /{short_code}` | Redirect with 307. Unknown codes return 404. |
| `DELETE /delete/{short_code}` | Remove the link. Missing codes return 404. |

The React app in [frontend/src/main.jsx](../frontend/src/main.jsx) already creates, copies, lists and removes links. It uses relative API paths. FastAPI serves the frontend on the same origin. API documentation is disabled.

**Keep this build local.** Anyone who can reach the existing API can list or delete links. CORS currently allows all origins, and generated URLs use the request host. Management permissions and trusted public URL configuration need to be in place before a public release.

## Ten daily milestones

Each session starts with a review of the actual changes and test results from the previous day. Paths after Day 1 are proposed. Confirm them against the current checkout before implementing that day.

### Day 1 — Separate the backend and check compatibility (60–90 min)

Extract connection handling, the URL table and the API schemas. Keep the routes, frontend and database layout unchanged. Use the [Day 1 walkthrough](#day-1-walkthrough) below.

Commit message — `refactor: separate URL persistence and API schemas with regression tests`

### Day 2 — Move existing links to PostgreSQL (120 min)

Follow the [Day 2 setup and verification guide](day-02.md) for this checkout. The Day 1 startup commands below describe the earlier SQLite version.

Revision `0001` creates the PostgreSQL schema. The one-time importer preserves IDs and codes and checks every link before committing. The primary key already has an index, so the baseline omits the redundant `ix_urls_id`.

Commit message — `feat: migrate existing short links to PostgreSQL with Alembic`

### Day 3 — Manage a link throughout its lifetime (90–120 min)

Update `main.py`, `models.py`, `schemas.py` and `migrations/versions/`. Add optional custom codes, UTC expiry, destination edits and deactivation. Keep automatic generation for a plain shorten request. Reserve static route names such as `all` and `assets`. Keep short codes globally unique. Allow distinct aliases for the same destination by replacing the global destination constraint with a scoped reuse policy.

Check a duplicate alias, a reserved path, expiry at the boundary, an edited target and a disabled link. The existing short address should survive destination edits.

Commit message — `feat: add custom aliases, expiration and link management`

### Day 4 — Give each account control of its own links (completed)

Add `auth.py` and update `main.py`, `models.py`, `schemas.py`, `migrations/versions/` and `frontend/src/main.jsx`. Add password hashing, short-lived signed JWTs, an authenticated user dependency and minimal login controls. Require ownership for management. Keep public redirects working. Decide how to assign legacy links to a verified owner before enabling private management. Prevent cross-account reuse of a destination from exposing another user's link.

Check missing and expired tokens, then sign in as two users. Neither should be able to list, edit or delete the other's links. Use the same destination for both users in one test.

Implemented in `auth.py`, `models.py`, `schemas.py`, `main.py`, migration `0003` and `frontend/src/main.jsx`. Historical links remain ownerless and continue to redirect. Read [Days 4–5](day-04-05.md) for the ownership decision and walkthrough.

Commit message — `feat: protect link management with JWTs and ownership checks`

### Day 5 — Count successful redirects (completed)

Update `main.py`, `models.py`, `schemas.py` and `migrations/versions/`. Store per-link daily totals with atomic PostgreSQL updates and expose owner-only counts. Define a click as a successful redirect request. Avoid storing raw visitor identifiers.

Implemented daily UTC counts using atomic upserts. Unknown, inactive and expired links add no clicks. Totals count requests, including bots, rather than distinct people. API tests cover counting and excluded redirects.

Commit message — `feat: track daily redirect counts per short link`

### Day 6 — Organize, find and share links (completed)

Update `main.py`, `models.py`, `schemas.py`, `requirements.txt` and `migrations/versions/`. Generate QR images from the short URL. Start with one folder per link, reusable tags, search and paginated status filters. Keep the existing list response compatible while React transitions to the new query.

Scan one QR code, filter a mixed list and check that another user's tags, folders and search results stay private. Inspect indexes for the owner and filter queries.

Implemented in migration `0004`, the organization models, filtered `GET /all`, the owner-only PNG QR route and the React dashboard. The response remains backward-compatible and adds optional folder/tag fields. See [Days 6–10](day-06-10.md).

Commit message — `feat: add QR downloads, folders, tags and link filters`

### Day 7 — Limit abuse without Redis (completed)

Add `rate_limit.py` and update `main.py`, `models.py` and `migrations/versions/`. Use atomic PostgreSQL counters per time window for login and link creation. Bound expired counter storage. Limit trusted hosts and CORS, and generate public links from the configured deployment origin.

Implemented in `rate_limit.py` and migration `0005`: shared PostgreSQL fixed-window counters, 10 auth attempts per source IP per 10 minutes, and 30 creates per account per minute. Excess requests return 429 with `Retry-After`; old windows are pruned on incoming rate-limited requests. Trusted hosts, CORS and an optional public origin are configurable. Proxy-provided client IP headers are not trusted.

Commit message — `feat: enforce PostgreSQL rate limits and trusted link origins`

### Day 8 — Connect the React interface (completed)

Extend `frontend/src/main.jsx` and `frontend/src/style.css`. Extract shared requests to `frontend/src/api.js` as they grow. Connect link controls, search, folders, tags, QR downloads and a small analytics view. Preserve copy feedback, errors and mobile layout. Prioritize the complete flow over additional charts.

The dashboard now covers create, copy, edit destination, delete, deactivate, analytics, QR download, search, folder/tag/status filters and pagination. Vite production build passes.

Commit message — `feat: manage and inspect short links in the React dashboard`

### Day 9 — Test the full stack and automate checks (completed in code)

Expand `tests/`, add `Dockerfile`, `.dockerignore`, `compose.yaml` and `.github/workflows/ci.yml`. Run migrations on a clean PostgreSQL test service. Run backend tests and a locked frontend build in GitHub Actions. Build the app image and start it with a persistent PostgreSQL volume.

GitHub Actions checks migrations and PostgreSQL tests, builds React, then builds the Docker image. Docker Compose includes a persistent database volume and startup migrations. The local Docker Desktop Linux engine is stopped in this environment, so image startup still needs a Docker daemon to verify.

Commit message — `ci: test URL Shortener against PostgreSQL and build the Docker app`

### Day 10 — Document and verify a release (completed)

Finish `README.md`, `.env.example` and the deployment configuration for the selected host. Document environment variables, backups, migrations and rollback. A live deployment depends on a hosting account, database access and a confirmed target. Check HTTPS and smoke-test one disposable link after release. If hosting access is unavailable, record the outstanding deployment step.

Added [README](../README.md), `.env.example`, Compose configuration and release settings. Local setup, backups, secrets, migration checks and deployment settings are documented. A public hosting provider and HTTPS domain have not been selected or configured.

Commit message — `docs: document setup, deployment and release verification`

## Day 1 walkthrough

Follow a single click on **Shorten** through these files.

1. [frontend/src/main.jsx](../frontend/src/main.jsx) posts an address to `/shorten`.
2. [schemas.py](../schemas.py) describes the request and response. Pydantic rejects invalid URLs before the handler saves anything.
3. [main.py](../main.py) handles the request and decides whether to reuse a code or create one. Keep static GET routes ahead of the catch-all redirect.
4. [database.py](../database.py) provides one SQLAlchemy session per request. The session closes when the request finishes.
5. [models.py](../models.py) defines the existing `urls` table and uniqueness constraints. The database still handles simultaneous inserts safely.
6. [tests/test_links.py](../tests/test_links.py) substitutes an in-memory engine before FastAPI starts. It checks the existing API independently of the local link history.

### Run from PowerShell

This checkout already has a Python 3.10 virtual environment named `.env`. Here it is a directory. For a fresh checkout create `.venv` with `py -3.10 -m venv .venv` and replace `.env` with `.venv` in the commands below. Use Node 24 for the frontend. Run `npm.cmd --prefix frontend ci` on a fresh checkout or after the lockfile changes.

```powershell
.\.env\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.env\Scripts\python.exe -m unittest discover -s tests -v
npm.cmd --prefix frontend run build
.\.env\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Expect three passing tests. The server loads the frontend build at startup, so build first. Open [URL Shortener](http://127.0.0.1:8000/) and check that an existing saved link is still visible.

### Manual review

1. Use a new test destination such as `https://example.com/?check=day1-123`. If it is already listed, use another query value.
2. Click **Shorten**, copy the link and open it. Check that it redirects to the test destination.
3. Submit the same address again. The code should match, with only one saved entry for that address.
4. Refresh. Remove only the test entry you just created. Its short URL should now return 404. Keep the original saved links.
5. Stop the local server with Ctrl+C. Run `git status --short` and `git diff --check`. Review the newly added files as well as the tracked diff.

### Commit after review

```powershell
git add -- .gitignore main.py database.py models.py schemas.py requirements.txt requirements-dev.txt tests/test_links.py docs/upgrade-plan.md
git diff --cached --stat
git diff --cached --check
git commit -m "refactor: separate URL persistence and API schemas with regression tests"
```

Stop here for a review of the actual diff and test output. Before any push, confirm the intended GitHub remote. Before Day 2, keep a separate backup of `urls.db`.

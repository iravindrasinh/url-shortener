# URL Shortener

A small full-stack URL shortener built with FastAPI, PostgreSQL and React. Accounts can create links, choose custom codes, set an expiration, group links with folders and tags, see daily redirect counts, and download a QR code. Link management is private to the owning account; short-link redirects are public.

## Run locally on Windows

This repository's existing Windows setup uses a Python virtual environment in `.env` (it is a directory here). Start the local PostgreSQL cluster and FastAPI app with:

```powershell
.\start.cmd
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000), create an account and sign in. On a fresh checkout, install the backend and frontend dependencies first:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

Copy `.env.example` to `.env.local`, set `DATABASE_URL`, and replace `JWT_SECRET` with a randomly generated secret. `.env.local` is ignored by Git. The app loads it automatically. If using the repository's local PostgreSQL launcher, follow [the database setup guide](docs/day-02.md) for its role and password file.

## Docker Compose

Docker Desktop can run the app and its PostgreSQL database together. This checkout uses `.env` as its Python virtual-environment directory, so copy `.env.compose.example` to a private `.env.compose` file and replace both example values.

Then run:

```powershell
docker compose --env-file .env.compose up --build -d
docker compose --env-file .env.compose ps
```

Open [http://localhost:8000](http://localhost:8000). Compose stores PostgreSQL data in the named `postgres_data` volume. To stop the containers and keep data, run `docker compose --env-file .env.compose down`. `docker compose --env-file .env.compose down -v` deletes the database volume. Set private values before exposing the service anywhere.

## How the app works

1. React sends a URL and optional custom code, expiration, folder and tags to FastAPI.
2. Pydantic checks the request. SQLAlchemy saves the short link in PostgreSQL under the signed-in account.
3. Visiting a short URL checks its active and expiration state, atomically increments that day's count, then redirects to the destination.
4. The React dashboard calls owner-checked routes for link search, filtering, edits, analytics and QR downloads.

Passwords are stored as Argon2 hashes. The API issues a signed JWT that expires after 30 minutes. The browser keeps it in session storage. Daily analytics count successful redirect requests, including automated traffic, and do not identify distinct visitors. Rate limits use atomic counters in PostgreSQL; this project does not use Redis.

Existing links imported before accounts were added remain ownerless because the old database had no account information. They still redirect, but they do not appear in a new account's private list.

## Main routes

| Route | Purpose |
| --- | --- |
| `POST /auth/register`, `POST /auth/login` | Create an account or sign in |
| `POST /shorten` | Create a link (signed in) |
| `GET /all` | Search and filter your links with `search`, `folder`, `tag`, `active`, `offset`, and `limit` query parameters |
| `GET /folders`, `GET /tags` | List your folder and tag names |
| `PATCH /manage/{short_code}` | Edit a destination, expiration, folder or tags |
| `POST /manage/{short_code}/deactivate` | Stop a link from redirecting |
| `GET /analytics/{short_code}` | Read owner-only daily counts |
| `GET /qr/{short_code}.png` | Download an owner-only PNG QR code |
| `DELETE /delete/{short_code}` | Delete a link and its click records |
| `GET /{short_code}` | Public redirect |

API documentation routes are disabled.

## Database migrations and configuration

Alembic applies schema changes at startup in Docker Compose. For local development, the launcher checks the database revision; apply changes explicitly with:

```powershell
.\.env\Scripts\python.exe -m alembic upgrade head
```

Important environment settings:

| Setting | Use |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string |
| `JWT_SECRET` | Private key used to sign login tokens |
| `PUBLIC_BASE_URL` | Optional public origin used in generated short URLs and QR codes |
| `ALLOWED_HOSTS` | Comma-separated accepted HTTP host names |
| `CORS_ORIGINS` | Comma-separated allowed browser origins |

Before deployment, set a strong database password, a random JWT secret, a valid HTTPS `PUBLIC_BASE_URL`, the exact `ALLOWED_HOSTS` and `CORS_ORIGINS`, and persistent PostgreSQL backups. Do not expose this service with development defaults. A hosted deployment is not configured by this repository.

## Verify changes

```powershell
$env:TEST_DATABASE_URL = 'postgresql+psycopg://url_app@127.0.0.1:55433/url_shortener_rehearsal'
.\.env\Scripts\python.exe -m unittest discover -s tests -v
.\.env\Scripts\python.exe -m alembic check
npm.cmd --prefix frontend run build
```

Tests use an in-memory database for API behavior and a temporary isolated PostgreSQL schema for migration and PostgreSQL counter checks. GitHub Actions runs those checks, builds React and builds the Docker image on pushes and pull requests to `main`.

## Learning notes

- [10-day upgrade plan](docs/upgrade-plan.md)
- [Days 4–5: authentication and click analytics](docs/day-04-05.md)
- [Day 2: PostgreSQL setup and migration notes](docs/day-02.md)

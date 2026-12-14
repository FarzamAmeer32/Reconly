# Reconly

Reconly helps accounts payable teams compare supplier invoices with purchase orders and goods receipts. It flags differences for a person to review; it never sends payments.

## Day 1 foundation

This first milestone sets up the API, PostgreSQL, database migrations, and Docker Compose. The invoice workflow, login, and AI extraction come in later milestones.

## Run locally with Docker

1. Install Docker Desktop and `uv`.
2. Copy `backend/.env.example` to `backend/.env` and replace the JWT secret with a random value of at least 32 characters.
3. From the project root, run `docker compose up --build`.
4. Open <http://localhost:8000/docs> for the API page.
5. Check <http://localhost:8000/health> for the API status.

The database starts with the Alembic migration that creates the users table. PostgreSQL data is kept in a named Docker volume. The credentials in Compose are for local development only; use private environment values for deployment.

## Run the backend checks locally

```powershell
cd backend
uv sync --dev
uv run pytest
```

The tests use a fresh temporary database for each test, so they do not need PostgreSQL.

## Day 2 API

- `POST /api/v1/auth/register` creates an account.
- `POST /api/v1/auth/login` returns a sign-in token.
- `GET /api/v1/auth/me` returns the signed-in account.
- `/api/v1/vendors` supports create, list, view, update, and delete.
- `/api/v1/purchase-orders` supports create, list, view, update, and delete.

Vendor and purchase order routes need a sign-in token. Each record belongs to the user who created it, and purchase orders can only use that user's vendors.

## Branch flow

- `main` stays empty until the finished project is ready.
- `dev` is the shared integration branch.
- Each milestone uses a named branch and merges into `dev` through a pull request.

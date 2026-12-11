# Reconly

Reconly helps accounts payable teams compare supplier invoices with purchase orders and goods receipts. It flags differences for a person to review; it never sends payments.

## Day 1 foundation

This first milestone sets up the API, PostgreSQL, database migrations, and Docker Compose. The invoice workflow, login, and AI extraction come in later milestones.

## Run locally with Docker

1. Install Docker Desktop and `uv`.
2. From the project root, run `docker compose up --build`.
3. Open <http://localhost:8000/docs> for the API page.
4. Check <http://localhost:8000/health> for the API status.

The database starts with the Alembic migration that creates the users table. PostgreSQL data is kept in a named Docker volume. The credentials in Compose are for local development only; use private environment values for deployment.

## Run the backend checks locally

```powershell
cd backend
uv sync --dev
uv run pytest
```

The local test checks the health handler directly and does not need PostgreSQL.

## Branch flow

- `main` stays empty until the finished project is ready.
- `dev` is the shared integration branch.
- Each milestone uses a named branch and merges into `dev` through a pull request.

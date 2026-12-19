# Reconly

Reconly helps accounts payable teams compare supplier invoices with purchase orders and goods receipts. It flags differences for a person to review; it never sends payments.

## Day 1 foundation

The first milestones set up the API, PostgreSQL, login, vendors, purchase orders, and invoice upload with text and AI extraction.

## Run locally with Docker

1. Install Docker Desktop and `uv`.
2. Copy `backend/.env.example` to `backend/.env`, replace the JWT secret with a random value of at least 32 characters, and add your GroqCloud key as `RECONLY_GROQ_API_KEY` to enable invoice extraction.
3. From the project root, run `docker compose up --build`.
4. Open <http://localhost:8000/docs> for the API page.
5. Check <http://localhost:8000/health> for the API status.

Docker includes Tesseract and English OCR data for scanned PDFs. PostgreSQL data and uploaded PDFs are kept in separate named volumes. The credentials in Compose are for local development only; use private environment values for deployment.

Compose prepares the upload volume for the API user before starting the backend. If you already have an upload volume, rebuild with `docker compose up --build` to apply the permission fix. Your saved files stay in the volume.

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

## Day 3 invoice upload

- `POST /api/v1/invoices/upload` accepts a PDF for the signed-in user. It saves the file privately, reads text, uses OCR on pages with little readable text, and asks GroqCloud to return invoice fields and line items.
- `GET /api/v1/invoices` lists that user's invoices. `GET /api/v1/invoices/{id}` shows one invoice and its line items.
- Uploads are limited to 10 MB and 20 pages. If extraction cannot finish or required fields are unclear, the invoice stays available with `needs_review` status.
- This route uses a normal synchronous function because PDF reading, OCR, and the Groq SDK are synchronous. FastAPI runs it in a worker thread. One upload uses one thread while it works, but its database connection is released before OCR and GroqCloud start. The GroqCloud call has a 60-second timeout. A future high-volume version can move extraction to a separate job queue.
- Set `RECONLY_GROQ_MODEL` to change the model. The default is `openai/gpt-oss-20b`. Reconly checks the returned JSON with Pydantic before saving it.

## Day 4 reconciliation

- Add PO lines with `POST /api/v1/purchase-orders/{id}/items` and record received goods with `POST /api/v1/goods-receipts`.
- Run `POST /api/v1/invoices/{id}/reconcile` to compare the invoice supplier and PO number, item codes or descriptions, quantities, prices, currencies, totals, and duplicate invoice numbers.
- Read the latest saved result with `GET /api/v1/invoices/{id}/reconciliation`. Results include a match score and a list of issues for a person to review.
- The comparison uses fixed Python rules and exact decimal amounts. The model reads the document. Python handles financial calculations, and people review the results.

## Branch flow

- `main` stays empty until the finished project is ready.
- `dev` is the shared integration branch.
- Each milestone uses a named branch and merges into `dev` through a pull request.

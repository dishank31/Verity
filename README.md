# Verity — Digital Munshi

An AI-powered financial management platform ("Digital Munshi") for Indian MSMEs. Verity turns unstructured financial inputs (UPI/SMS/WhatsApp messages, invoice images, PDFs, and CSV bank statements) into structured financial records, cash-flow insights, payment reminders, forecasts, and investor pitch decks.

---

## 1. Tech Stack

### Backend (`backend/`)
| Concern | Implementation |
|---|---|
| Web framework | **FastAPI** (`uvicorn`) + `slowapi` rate limiting |
| ORM & Database | **SQLModel** / **SQLAlchemy 2** + **PostgreSQL** (Supabase in prod, SQLite fallback in dev) |
| Migrations | **Alembic** (`001` → `004`) |
| Validation | **Pydantic v2** (`schemas/invoice.py`, `schemas/ai_outputs.py`, `utils/llm_validation.py`) |
| Auth & Multi-tenancy | **PyJWT** access tokens + **Argon2id** (`pwdlib`) + HttpOnly rotating refresh sessions |
| OCR & Documents | **Pillow** + **pytesseract** (with lazy **EasyOCR** fallback) + **pypdf** |
| LLM Layer | **Google Gemini** (`google-generativeai`) + multi-provider router (`Groq`, `OpenRouter`, `Ollama`) with bounded retries, exponential backoff + jitter, cooldowns, and `AICacheEntry` cache |
| Background Jobs | DB-backed durable `BackgroundJob` queue (`workers/jobs.py`, `workers/scheduler.py`) |
| Messaging | **Twilio** WhatsApp Business API + signature validation |
| Testing | **pytest** (`9` test suites with isolated in-memory SQLite DB & mocked providers) |

### Frontend (`frontend/`)
- **Next.js 16** (App Router), **React 19**, **TypeScript**
- **Tailwind CSS v4**, **Recharts**, **GSAP**, **Lucide React**, **Axios** (in-memory Bearer token + single-flight refresh cookie)

---

## 2. Key Architecture

### Invoice OCR & Ingestion Pipeline
1. **File Validation (`utils/ocr.py`)**: Checks size (`MAX_UPLOAD_BYTES`), extension/MIME (`JPG`, `JPEG`, `PNG`, `WebP`, `PDF`), and decodes/verifies image headers via Pillow. Rejects oversized (`413`), unsupported (`415`), or corrupted (`400`) uploads.
2. **Preprocessing & OCR (`utils/ocr.py`)**: Corrects EXIF orientation, normalizes grayscale/contrast, upscales small scans, and extracts text via `pytesseract` (or lazy `EasyOCR` fallback) or `pypdf` for text PDFs.
3. **Structured AI Extraction (`agents/parser_agent.py`, `agents/vision_agent.py`)**: Extracts GSTINs, invoice/due dates (Indian & ISO formats), subtotal, CGST/SGST/IGST/tax, discount, total, line items, and payment status without fabricating missing fields.
4. **Pydantic & Business-Rule Validation (`schemas/invoice.py`)**: Validates monetary values, dates, GSTIN format, and financial total consistency within `INVOICE_TOTAL_TOLERANCE`.
5. **Persistence & Idempotency (`services/invoice_services.py`)**: Logs `RawEvent`, detects duplicate invoices per business (`idempotency_key` + `invoice_number`), matches/creates `Contact` without duplication, and persists `Invoice` as an obligation—creating a linked `Transaction` only when genuine payment evidence exists.

### Centralized LLM Validation & Retry (`utils/llm_validation.py`, `utils/llm.py`)
- Handles Markdown-fenced JSON, extra prose, empty responses, and Pydantic v2 validation errors (`LLMValidationError`).
- Retries transient errors and schema validation failures up to `LLM_MAX_RETRIES` (default `3`) with exponential backoff + jitter, while failing fast on permanent auth/config errors and honoring rate-limit cooldowns.

### Authentication & Tenant Isolation (`dependencies/auth.py`, `utils/auth.py`, `routers/auth.py`)
- Registration creates a `Business` (with public `business_uid`) and `User` (Argon2id password hash) atomically.
- Short-lived JWT access tokens + rotating HttpOnly refresh cookies with reuse detection.
- Every business endpoint resolves tenant scope via `get_current_business_id` and enforces `enforce_business_access` against cross-tenant access.

### Asynchronous Background Processing (`workers/jobs.py`, `workers/scheduler.py`, `routers/jobs.py`)
- `POST /jobs/invoice`, `POST /jobs/csv`, `POST /jobs/report`, `POST /jobs/pitchdeck`, `POST /jobs/risk` return `202 Accepted` with a `job_id`.
- Workers claim `BackgroundJob` rows using isolated DB sessions (`pending` → `processing` → `completed` | `failed`), enforce retry limits, and clean up staged temporary files reliably.
- `GET /jobs/{job_id}` and `GET /jobs/{job_id}/result` enforce business ownership checks (`404` for other tenants).

---

## 3. Running Locally

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # set JWT_SECRET, DATABASE_URL, GEMINI_API_KEY
alembic upgrade head
uvicorn main:app --reload --port 8000
```
API docs (Swagger): `http://127.0.0.1:8000/docs`

Optional standalone worker & scheduler processes (when running `EMBEDDED_WORKER_ENABLED=false`):
```bash
cd backend
python -m workers.jobs
python -m workers.scheduler
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`. Configure `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000` in `frontend/.env.local`.

### Running Tests & Checks
```bash
# Backend unit & integration tests (isolated DB, mocked external AI/OCR)
cd backend
pytest -v

# Frontend lint & production build
cd frontend
npm run lint
npm run build
```

---

## 4. Database Migrations

Alembic revisions (`backend/migrations/versions/`):
- `001_initial_schema.py`: Core `business`, `user`, `contact`, `invoice`, `transaction`, `rawevent` tables.
- `002_auth_system.py`: Extended `business` (`business_uid`, GSTIN, Udyam, verification), `user` (`password_hash`), `authsession`, `useridentity`.
- `003_rich_invoice_schema.py`: Rich `invoice` review workflow schema.
- `004_complete_upgrade.py`: GST invoice fields (`seller_gstin`, `buyer_gstin`, `cgst`, `sgst`, `igst`, `discount`, `paid_amount`, `idempotency_key`, `validation_warnings`), `user.name`, `rawevent.status`, `aicacheentry`, and `backgroundjob`.

Run migrations against PostgreSQL or local DB:
```bash
cd backend
alembic upgrade head
```

---

## 5. Environment Variables

See `backend/.env.example` for all supported variables:
- **Database**: `DATABASE_URL` (PostgreSQL/Supabase connection string in production; SQLite fallback in dev)
- **Auth**: `JWT_SECRET` (or `JWT_SECRET_KEY`), `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `COOKIE_SECURE`, `COOKIE_SAMESITE`
- **AI / LLM**: `GEMINI_API_KEY`, `LLM_MODEL`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `AI_MODE`, `LLM_MAX_RETRIES`, `LLM_RETRY_BASE_DELAY`, `LLM_RETRY_MAX_DELAY`
- **OCR & Uploads**: `MAX_UPLOAD_BYTES`, `INVOICE_TOTAL_TOLERANCE`, `TESSERACT_CMD`, `OCR_ENABLE_EASYOCR_FALLBACK`
- **Workers**: `EMBEDDED_WORKER_ENABLED`, `WORKER_POLL_INTERVAL_SECONDS`, `WORKER_MAX_CONCURRENCY`, `JOB_TIMEOUT_SECONDS`
- **Security & Integrations**: `ENVIRONMENT`, `CORS_ORIGINS`, `RATE_LIMIT_ENABLED`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM`

# Verity — Digital Munshi

## 1. Project description
Verity is an AI-powered financial management platform ("Digital Munshi") for Indian MSMEs (micro/small/medium businesses). It turns messy raw financial inputs (UPI messages, WhatsApp texts, SMS, POS slips, invoices, CSV bank statements) into structured data, then surfaces AI-generated insights, forecasts, risk flags, payment reminders, financial reports, and investor pitch decks.

---

## . What the Product Is

**Verity** is an AI-powered financial management platform for **Indian MSMEs**
(micro/small/medium businesses). The idea is to turn messy raw financial inputs
(UPI messages, WhatsApp texts, SMS, POS slips, invoices, CSV bank statements)
into structured data, then surface AI-generated insights, forecasts, risk flags,
payment reminders, financial reports, and investor pitch decks.

Target user: a small business owner (e.g. "Dishank" / "TechFlow Solutions" in the
seed data). Language/currency context is **INR** and **English/Hinglish/Hindi**.

The system is split into:
- A **Python FastAPI backend** (the `backend/` folder) — ingestion, AI "agents",
  persistence, and a JSON REST API.
- A **Next.js 16 frontend** (the `frontend/` folder) — dashboard, insights,
  actions (WhatsApp reminders), pitch-deck generator.

---

## 2. Tech Stack

### Backend (`backend/`)
| Concern | Choice |
|---|---|
| Web framework | **FastAPI** 0.122 (`uvicorn` for serving) |
| ORM / models | **SQLModel** (SQLAlchemy + Pydantic combined) |
| Database | **SQLite** (`verity.db`, file-based) |
| LLM | **Google Gemini** via `google-generativeai` (`gemini-2.5-flash` default) |
| WhatsApp delivery | **Twilio** (`twilio` SDK) WhatsApp Business API |
| Data / parsing | `pandas`, `Pillow`, `pytesseract` (OCR declared in deps but not wired up) |
| Auth / tokens | `PyJWT` declared in deps, **not used anywhere yet** |
| Config | `python-dotenv`, `config.Settings` |
| Logging | stdlib `logging` wrapper (`utils/logger.py`) |
| Tests | `unittest` (no pytest yet) |

> Note: `requirements.txt` is pinned (e.g. `fastapi==0.122.0`,
> `sqlmodel==0.0.27`, `google-generativeai==1.5.2.0`, `twilio==9.8.7`).
> It was saved with a BOM/odd encoding but the content is valid.

### Frontend (`frontend/`)
| Concern | Choice |
|---|---|
| Framework | **Next.js 16** (App Router), **React 19** |
| Language | **TypeScript** (strict) |
| Styling | **Tailwind CSS v4** (`@tailwindcss/postcss`) + dark mode |
| Animations | **GSAP** (`gsap`) for hero/card entrances |
| Charts | **Recharts** (AreaChart on dashboard) |
| Icons | **lucide-react** |
| HTTP | **axios** (`lib/api.ts`) |
| Runtime config | `NEXT_PUBLIC_API_URL` (defaults to `http://127.0.0.1:8000`) |

---

## 3. Repository Layout

```
verity/
├── PROJECT_GUIDE.md            <- this file
├── package.json                <- STALE duplicate of frontend deps (see §17)
├── .gitignore                  <- ignores /backend/.env, node_modules, *.db, etc.
├── package-lock.json           <- root lock (stale, mirrors frontend)
├── verity.db                   <- SQLite DB at repo root (gitignored)
├── backend/
│   ├── main.py                 <- FastAPI app, CORS, router registration, startup init_db()
│   ├── config.py               <- Settings (env-driven)
│   ├── db.py                   <- engine, init_db(), get_session()
│   ├── requirements.txt
│   ├── .env                    <- REAL secrets (GEMINI + TWILIO keys) — see §18 SECURITY
│   ├── .env.example
│   ├── .gitignore
│   ├── seed_db.py              <- seeds business #1 + contacts/tx/invoices
│   ├── verify_data.py          <- prints business/tx counts
│   ├── debug_agents.py         <- manual end-to-end debug of agents
│   ├── test_all_layers_mocked.py  <- the only real test (mocked LLM)
│   ├── models/                 <- SQLModel tables (Business, Contact, Invoice, Transaction, RawEvent, Base)
│   ├── schemas/                <- Pydantic request/response models (8 files; 2 empty)
│   ├── routers/                <- 11 API routers (HTTP layer)
│   ├── agents/                 <- 9 AI "agents" (LLM prompt wrappers)
│   ├── services/               <- business logic (4 empty, 2 real)
│   ├── utils/                  <- llm, whatsapp, logger (real); ocr/parsing/constants/datetime EMPTY
│   ├── workers/                <- jobs.py, scheduler.py — BOTH EMPTY (no background work yet)
│   └── tests/                  <- __init__, test_cashflow, test_ingest, test_parser — ALL EMPTY
└── frontend/
    ├── package.json            <- the REAL package.json (next 16.0.10, react 19.2, axios, recharts, tailwind 4)
    ├── next.config.ts, tsconfig.json, next-env.d.ts
    ├── .env                    <- NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
    ├── .gitignore
    ├── README.md               <- default create-next-app README
    ├── types.ts                <- shared TS interfaces
    ├── lib/api.ts              <- axios instance
    └── app/
        ├── globals.css         <- Tailwind v4 import + theme vars
        ├── layout.tsx          <- root layout (Navbar + Background + footer)
        ├── page.tsx            <- DASHBOARD (cashflow + chart + insights + forecast)
        ├── insights/page.tsx   <- Insights list page
        ├── pitchdeck/page.tsx  <- Pitch-deck generator page
        └── actions/send-reminder/page.tsx  <- WhatsApp reminder form
    └── components/
        ├── Navbar.tsx          <- nav + dark/light toggle
        └── Background.tsx      <- animated gradient blobs (GSAP)
```

---

## 4. Backend Architecture & Data Flow

Layered design (outer → inner):

```
HTTP Request
   │
   ▼
routers/        (FastAPI endpoints, validation via schemas/, Depends(get_session))
   │  calls
   ▼
agents/         (LLM prompt wrappers; each returns a parsed dict; some have fallbacks)
   │  uses
   ▼
utils/llm.py    (single Gemini entry point: generate_content(prompt, context))
services/       (DB-aware business logic; e.g. parse_and_save_transaction, compute_business_metrics)
   │  uses
   ▼
models/ + db.py (SQLModel tables, SQLite session)
```

**Key design fact:** most routers call an `agents/*` function directly and pass back
its dict. A few routers also call `services/pitchdeck_service.compute_business_metrics`
to derive numbers from the DB before handing them to an agent.

**Ingestion is currently "parse-only" through the API** — see §16 bug #2.

---

## 5. Data Model (`backend/models/` — SQLModel tables)

All tables are created on startup by `db.init_db()` → `SQLModel.metadata.create_all(engine)`.

| Table | Fields | Notes |
|---|---|---|
| `Base` | (none) | Empty base `SQLModel`. Not used as a table. |
| `Business` | `id`, `name`, `owner_name?`, `industry?`, `location?`, `created_at` | Top-level entity. Seed = id 1 "TechFlow Solutions". |
| `Contact` | `id`, `business_id FK`, `name`, `type` (`customer`\|`supplier`, default `customer`), `phone?` | A customer or supplier. |
| `Invoice` | `id`, `business_id FK`, `contact_id FK?`, `amount`, `type` (`receivable`\|`payable`), `status` (default `pending`), `due_date?`, `description?` | Status values used in code: `pending`, `overdue`. No `paid` status logic yet. |
| `Transaction` | `id`, `business_id FK`, `invoice_id FK?`, `direction` (`inflow`\|`outflow`), `amount`, `method` (default `other`), `category` (default `other`), `date`, `raw_text?`, `source` (default `manual`) | Core financial ledger row. |
| `RawEvent` | `id`, `business_id FK`, `source`, `raw_text`, `created_at` | **Declared but NEVER written anywhere** (no code path inserts a RawEvent). Orphan model. |

`models/__init__.py` is **empty** — models are imported individually.

---

## 6. AI Agents (`backend/agents/` — 9 agents)

Each agent wraps a prompt + `utils.llm.generate_content`. `agents/__init__.py` is empty.

| Agent file | Function(s) | What it does | Fallback if LLM fails? |
|---|---|---|---|
| `parser_agent.py` | `parse_transaction_with_ai(raw_text)` | Parses free text (UPI/SMS/WhatsApp/POS) → JSON: direction, amount, currency, method, counterparty_name, category, invoice{has_invoice, invoice_number, due_date}, notes. | **Yes** — returns safe default dict (`direction: inflow, amount: 0`). |
| `parser_agent.py` | `parse_invoice_with_ai(ocr_text)` | Parses invoice OCR → JSON: invoice_number, seller, buyer, total_amount, due_date, issue_date, items[]. | **No** — returns `{"error": ...}`. |
| `csv_agent.py` | `map_csv_columns_with_ai(headers, sample_rows)` | Maps CSV columns → internal schema (date_column, amount_column, description_column, category_column). | **No**. |
| `enrichment_agent.py` | `match_ledger_entry(transaction, db_snapshot)` | Matches a tx to existing contact/invoice → JSON with contact_match/invoice_match. | **No**. |
| `enrichment_agent.py` | `categorize_transaction(description, metadata)` | Categorizes a tx → JSON category/sub_category/tax_code. | **No**. |
| `forecast_agent.py` | `explain_forecast(forecast_data)` | Asks LLM to explain a forecast → JSON summary/key_drivers/recommendations. | **Yes** — hardcoded improving-cashflow mock. |
| `insight_agent.py` | `generate_insights(metrics)` | Turns metrics → JSON list of insight objects (type/severity/title/description/actionable_advice). | **Yes** — 3 hardcoded insights. |
| `reminder_agent.py` | `generate_payment_reminder(context)` | Builds a WhatsApp reminder message → JSON `{message}`. | **Yes** — local template (see `_fallback_template`). Comment says "Tries Grok" but actually uses Gemini. |
| `report_agent.py` | `generate_financial_report(metrics)` | Credit-analyst report → JSON executive_summary/credit_score_rationale/sections[]. | **No**. |
| `risk_agent.py` | `analyze_risk_and_demand(recent_txs, metrics)` | Flags late-payment risk + demand signals → JSON. | **No**. |
| `pitchdeck_agent.py` | `generate_pitchdeck_outline(metrics)` | Investor pitch deck → JSON title/subtitle/slides[title,bullets]. | **Yes** — multi-slide mock deck. |

**Single LLM entry point:** `utils/llm.generate_content(prompt, context, model=None)`.
- Configures Gemini with `prompt` as `system_instruction`, sends `context` as user input.
- Forces `response_mime_type="application/json"`, `temperature=0.2`.
- Returns `json.loads(response.text)`.
- On missing key or any exception returns `{"error": "..."}`. Agents that have fallbacks
  check for `"error"` in the result; agents without fallbacks surface that error dict.

---

## 7. API Endpoints (`backend/routers/`)

All routers are registered in `main.py` with prefixes. No auth on any endpoint.

| Method & Path | Router file | Body in | What it does | Returns |
|---|---|---|---|---|
| `GET /` | main | — | Health check | `{"message":"Welcome to Verity API"}` |
| `POST /business/create` | business | `Business` | Insert business | `Business` row |
| `GET /business/list` | business | — | List businesses | `List[Business]` |
| `POST /ingest/transaction` | ingest | `{business_id, raw_text}` | Parse text → tx (NOT saved) | `{parsed_transaction}` |
| `POST /ingest/invoice` | ingest | `{ocr_text}` | Parse invoice OCR | `{parsed_invoice}` |
| `POST /ingest/csv` | ingest | `{headers, rows}` | Map columns + re-key rows | `{parsed_transactions}` |
| `POST /enrichment/match` | enrichment | `{transaction, ledger_context}` | Ledger match | `{match_result}` |
| `POST /risk/analyze` | risk | `{history, context}` | Risk/demand analysis | `{risk_analysis}` |
| `POST /insights/generate` | insights | `{metrics}` | Insights from metrics | `{insights}` |
| `GET /insights/{business_id}` | insights | — | Compute metrics → insights | `{insights}` |
| `POST /actions/send_whatsapp_reminder` | actions | `SendReminderRequest` | Gen message + send WhatsApp | `{message, delivery}` |
| `POST /forecast/explain` | forecast | `{forecast_data}` | Explain forecast | `{summary, recommendations,...}` |
| `GET /forecast/{business_id}` | forecast | — | Metrics → forecast explain | same |
| `POST /reports/financial` | reports | `{metrics}` | Financial report | `{report}` |
| `POST /pitchdeck/generate` | pitchdeck | `{metrics?\|business_id?}` | Generate deck | `PitchdeckResponse` |
| `GET /cashflow/summary/{business_id}` | cashflow | — | Totals (inflow/outflow/net) | `{total_inflow, total_outflow, net_balance}` |
| `POST /webhooks/whatsapp` | webhooks | form `From`,`Body` | Twilio webhook receiver | `"OK"` (logs only) |

`routers/__init__.py` is empty. Endpoints are imported in `main.py` via `from routers import ...`.

**Schemas** (`backend/schemas/`, Pydantic):
- Populated: `ingest` (Transaction/Invoice/CSV parse req+resp), `enrichment` (LedgerMatch),
  `forecast` (ForecastExplain), `insights` (InsightGenerate), `pitchdeck` (PitchdeckReq/Slide/Resp),
  `reports` (FinancialReport), `risk` (RiskAnalysis), `actions` (Reminder req/resp).
- **EMPTY:** `cashflow.py`, `__init__.py`.
- `routers/actions.py` defines its OWN `SendReminderRequest`/`SendReminderResponse`
  Pydantic models inline (does NOT use `schemas/actions.py`). So `schemas/actions.py` is redundant.

---

## 8. Services Layer (`backend/services/`)

| File | Status | Details |
|---|---|---|
| `parser_services.py` | **Implemented** | `parse_and_save_transaction(session, business_id, raw_text, source)` — calls `parse_transaction_with_ai`, upserts a `Contact` (by name), creates an `Invoice` if `has_invoice`, creates the `Transaction`, links FK. **This is the only path that writes parsed data to DB — but it is NOT wired to any router.** |
| `invoice_services.py` | **Stub** | `recompute_invoice_status(invoice)` — body is `pass`. Invoice `status` is never actually computed. |
| `pitchdeck_service.py` | **Implemented** | `compute_business_metrics(session, business_id)` → dict of metrics; `create_pitchdeck(session, business_id)` → calls the pitchdeck agent. **See §16 bug #1 — this function has a `NameError` bug.** |
| `action_services.py` | **EMPTY** | Placeholder only. |
| `cashflow_services.py` | **EMPTY** | Placeholder only. (Cashflow router calls `pitchdeck_service.compute_business_metrics` directly instead.) |
| `insight_services.py` | **EMPTY** | Placeholder only. |
| `transaction_services.py` | **EMPTY** | Placeholder only. |
| `__init__.py` | **EMPTY** | — |

`compute_business_metrics` returns: `business_id, business_name, industry, location,
monthly_revenue (dict yyyy-mm→sum inflow), total_inflow_last_3m, total_outflow_last_3m,
revenue_growth_percent (last month vs prev), overdue_amount`.

---

## 9. Utils (`backend/utils/`)

| File | Status | Purpose |
|---|---|---|
| `llm.py` | **Implemented** | `generate_content(prompt, context, model=None)` — Gemini wrapper (see §6). |
| `whatsapp.py` | **Implemented** | `send_whatsapp_message(to_phone_e164, message)` — Twilio client; if creds missing, prints `[MOCK WHATSAPP]` and returns `{status:"mock",...}`. |
| `logger.py` | **Implemented** | `get_logger(name)` — stream handler, INFO level. |
| `ocr.py` | **EMPTY** | Intended for `pytesseract`; not implemented. |
| `parsing.py` | **EMPTY** | Intended helpers; not implemented. |
| `constants.py` | **EMPTY** | Intended constants; not implemented. |
| `datetime.py` | **EMPTY** | Intended date helpers; not implemented. |
| `__init__.py` | **EMPTY** | — |

> `pytesseract`, `Pillow`, `PyJWT` are in `requirements.txt` but **not imported anywhere** in the code yet.

---

## 10. Workers (`backend/workers/`)

**Entirely empty.** `jobs.py`, `scheduler.py`, `__init__.py` all contain nothing.
There is **no background job system, no scheduler, no async task runner**. The
webhook receiver (`routers/webhooks.py`) only logs and returns "OK" — it does not
enqueue work. Any "autonomous/recurring" behavior (e.g. auto-sending reminders for
overdue invoices) is NOT implemented.

---

## 11. Frontend (`frontend/`)

### Pages (`app/`)
- **`app/page.tsx` (Dashboard):** Fetches `/cashflow/summary/{id}`, `/insights/{id}`,
  `/forecast/{id}` via `Promise.allSettled`. Shows 3 metric cards (Net Balance, Total
  Inflow, Total Outflow), a Recharts AreaChart (mock `chartData` hardcoded Jan–Jun),
  a Forecast card, and top-3 Insights. Uses **GSAP** for entrance animation. On any
  fetch failure it falls back to **hardcoded mock data** (so the UI works even with no
  backend). Business id selector defaults to `1`.
- **`app/insights/page.tsx`:** Lists insights for a business id (default 1). On error,
  falls back to 4 mock insights. Severity-colored badges. Uses GSAP stagger.
- **`app/pitchdeck/page.tsx`:** Form with business id → `POST /pitchdeck/generate`.
  Renders slides as cards. On error falls back to a **mock deck** that uses
  `{heading, bullets}` (note: the real API returns `{title, bullets}` — see §16 bug #5).
- **`app/actions/send-reminder/page.tsx`:** Form (customer, phone, invoice, amount,
  days overdue, tone, language) → `POST /actions/send_whatsapp_reminder`. On error
  returns a **mock delivery response**. Shows result card with delivery status.

### Components (`components/`)
- **`Navbar.tsx`:** Sticky nav (Dashboard/Insights/Actions/Pitchdeck), dark/light
  toggle persisted to `localStorage`, active-route highlighting.
- **`Background.tsx`:** Two GSAP-animated gradient blobs behind content.

### Shared
- **`lib/api.ts`:** `axios` instance, `baseURL = NEXT_PUBLIC_API_URL` (default
  `http://127.0.0.1:8000`), header `ngrok-skip-browser-warning: 1`.
- **`types.ts`:** TS interfaces — `CashflowSummary`, `Insight` (has `call_to_action`),
  `ForecastResponse`, `SendReminderRequest`, `ReminderResponse`, `PitchdeckRequest`,
  `Slide {heading, bullets}`, `PitchdeckResponse`. 
  > ⚠️ Frontend `Insight.call_to_action` and `Slide.heading` do **not** match the
  > backend field names (`actionable_advice`, `title`) — see §16 bugs #4/#5.
- **`app/globals.css`:** `@import "tailwindcss";` + CSS theme vars. Dark via
  `prefers-color-scheme` (the Navbar also toggles a `.dark` class manually).
- **`app/layout.tsx`:** Root layout, metadata "Verity - MSME Financial Dashboard",
  wraps children in Navbar + Background + footer.

### Config
- `frontend/package.json` is the real one (next 16.0.10, react 19.2.0, axios 1.13,
  recharts 3.5, gsap, lucide-react, tailwindcss 4, typescript 5, eslint 9).
- Scripts: `dev`, `build`, `start`, `lint`.
- `frontend/.env`: `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`.
- `next.config.ts`: empty/default.

---

## 12. Configuration & Environment

`backend/config.py` → `Settings` (loaded from `.env` via `python-dotenv`):
- `DATABASE_URL` (default `sqlite:///{BASE_DIR}/verity.db`)
- `GEMINI_API_KEY` — required for live AI; without it `generate_content` returns `{"error":...}`
- `LLM_MODEL` (default `gemini-2.5-flash`)
- `CORS_ORIGINS` (comma-split; default `*`)
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM`

`backend/.env` currently holds **real-looking credentials** (Gemini key + Twilio SID/token).
`backend/.env.example` documents all vars. See §18 (security).

---

## 13. Database & Seeding

- SQLite file: `verity.db` (both at repo root `D:\Verity\verity\verity.db` and
  `backend/verity.db` exist in the tree — the active one is whatever `DATABASE_URL`
  points to, i.e. `./verity.db` relative to `backend/`).
- `seed_db.py` → `seed_data()`: clears business #1 and recreates:
  - Business `TechFlow Solutions` (owner Dishank, Tech, Bangalore).
  - 4 contacts (Alpha/Beta customers, Gamma/Delta suppliers).
  - ~180 days of randomized Transactions (30% daily inflow, 20% daily outflow).
  - 3 Invoices (1 overdue receivable, 1 pending receivable, 1 pending payable).
  - Uses `random` — re-running reshuffles amounts.
- `verify_data.py` → prints business + transaction counts.
- `debug_agents.py` → runs metrics → insights → forecast → pitchdeck for business #1.
- Note: seed data has **outflow** transactions, which will **trigger the
  `compute_business_metrics` NameError** (§16 bug #1) when consumed by insights/forecast/cashflow/pitchdeck.

---

## 14. Tests & Helper Scripts

- `backend/test_all_layers_mocked.py`: the **only real test**. `unittest` class that
  mocks `config.settings.GEMINI_API_KEY` and patches every agent's `generate_content`
  to assert the parse/risk/insight/reminder/forecast/pitchdeck shapes. Run with
  `python test_all_layers_mocked.py` from `backend/`.
- `backend/tests/` directory exists but **all files are empty** (test_cashflow,
  test_ingest, test_parser, __init__). No pytest configuration.
- There is **no CI**, no lint config for backend, no `pre-commit`.

---

## 15. Implementation Status Summary

| Area | Status |
|---|---|
| FastAPI app + CORS + router wiring | ✅ Done |
| Data models (5 tables) | ✅ Done (RawEvent unused) |
| Schemas (request/response) | ✅ Mostly done (2 empty files) |
| AI agents (9) | ✅ Prompt wrappers done; 5 have fallbacks, 4 don't |
| Transaction parse + save to DB | ✅ Done in `parser_services` (NOT exposed via API) |
| Business CRUD | ✅ create + list |
| Insights / Forecast / Pitchdeck / Report / Risk / Enrichment / CSV / Invoice parsing | ✅ Endpoint + agent exist (parse-only or metrics-driven) |
| WhatsApp reminder send | ✅ Endpoint + agent + Twilio (mock if no creds) |
| Cashflow summary | ✅ Endpoint (calls metrics, **buggy function**) |
| Invoice status computation | ⚠️ Stub (`pass`) |
| Services (action/cashflow/insight/transaction) | ❌ Empty placeholders |
| Utils (ocr/parsing/constants/datetime) | ❌ Empty placeholders |
| Workers / scheduler / background jobs | ❌ Empty — no automation |
| RawEvent ingestion | ❌ Model exists, never written |
| Auth / multi-tenancy | ❌ None (business_id from URL) |
| Frontend pages | ✅ 4 pages, all with mock fallbacks |
| Frontend ↔ Backend field alignment | ⚠️ Mismatches (see §16) |
| Tests | ⚠️ 1 mocked test; empty test files |

---

## 16. Known Issues, Bugs & Inconsistencies (IMPORTANT)

These are the things an agent MUST know before "fixing" or "extending" behavior:

1. **`compute_business_metrics` NameError (CRITICAL).** In `services/pitchdeck_service.py`,
   the first `for t in txs:` loop references `last_keys` (inside an `if key in last_keys ...`)
   **before** `last_keys` is assigned (it's defined later at line ~44). For any business
   that has an **outflow** transaction, this raises `NameError`, crashing Insights,
   Forecast, Cashflow, and Pitchdeck endpoints (all of which call this function). The
   first loop's outflow branch is dead/buggy code; the real aggregation happens in the
   second loop. **Fix:** delete the broken first-loop outflow branch or define `last_keys`
   before the loop.

2. **Ingestion doesn't persist.** `POST /ingest/transaction` and `/invoice` only *parse*
   and return JSON; they do **not** save to the DB. The only DB-writing path is
   `parser_services.parse_and_save_transaction`, which is **not called by any router**.
   So no parsed data reaches SQLite through the API. `RawEvent` is never written at all.

3. **`/ingest/csv` is naive.** It calls `map_csv_columns_with_ai` for the header mapping,
   then simply **re-keys** each row by the mapping (Python dict rename). It does NOT call
   a per-row parsing function, despite the prompt's intent. The router file even contains
   a long commented-out deliberation about this.

4. **Insight field-name mismatch (frontend vs backend).** `insight_agent` (and its mock)
   emits `actionable_advice`, but `frontend/types.ts` `Insight` and `app/page.tsx` /
   `app/insights/page.tsx` expect `call_to_action`. Result: the "Recommended Action" box
   renders empty even with live data. Align one side (rename to `call_to_action` in the
   agent prompt/mock, or update the frontend type).

5. **Pitchdeck field-name mismatch.** Backend `PitchdeckSlide` uses `title`; frontend
   `Slide` and `app/pitchdeck/page.tsx` use `heading`. Live decks show blank slide titles;
   only the mock (which uses `heading`) looks right. Align to `title`.

6. **Label vs data mismatch in cashflow.** Backend comment says metrics are "last 3
   months" (`total_inflow_last_3m`), but the dashboard UI labels Total Inflow as
   "Last 30 days". Cosmetic inconsistency; clarify the intended window.

7. **Stale duplicate `package.json` at repo root.** `D:\Verity\verity\package.json`
   duplicates frontend deps with slightly different versions (`next ^16.2.1` vs real
   `next 16.0.10`). The frontend does NOT use the root one. Consider deleting the root copy.

8. **`agents/__init__.py` vs inline models in `routers/actions.py`.** The actions router
   defines its own request/response models instead of using `schemas/actions.py`
   (which is therefore dead code). Also `from agents import reminder_agent` is used in
   actions router (package-style import) while other routers use `from agents.x import y`.

9. **Comment says "Grok" but uses Gemini.** `reminder_agent.generate_payment_reminder`
   docstring/comments reference "Grok" but the code calls `utils.llm.generate_content`
   (Gemini). Misleading only.

10. **No `paid` invoice state / no recompute.** `recompute_invoice_status` is a stub, so
    invoices created via `parse_and_save_transaction` keep `status` from the model default
    (`pending`); overdue logic in `compute_business_metrics` filters `status == "overdue"`
    which only the seed data sets manually.

11. **No real forecasting/time-series.** "Forecast" is just the LLM *explaining* provided
    aggregates; there is no statistical projection. Same for "risk" — purely LLM judgment
    on passed-in data, no computed scores.

12. **Twilio webhook is a no-op.** Incoming WhatsApp replies are logged and return "OK";
    nothing parses or stores them.

---

## 17. How To Run

### Backend
```bash
cd backend
pip install -r requirements.txt
# ensure .env exists (copy .env.example -> .env, fill GEMINI_API_KEY + TWILIO_*)
uvicorn main:app --reload --port 8000
# API docs: http://127.0.0.1:8000/docs
```
> Imports are **absolute** (`from config import settings`), so you must run from the
> `backend/` directory (not repo root). `init_db()` runs on startup and creates tables.

Seed data:
```bash
cd backend
python seed_db.py      # populates business #1
python debug_agents.py # exercises metrics/insights/forecast/pitchdeck
python test_all_layers_mocked.py  # runs the mocked unit test
```

### Frontend
```bash
cd frontend
npm install
npm run dev
# open http://localhost:3000
```
Frontend talks to `NEXT_PUBLIC_API_URL` (default `http://127.0.0.1:8000`).
All pages degrade gracefully to mock data if the backend is unreachable.

---

## 18. Security Notes (read before committing)

- **`backend/.env` is committed to git** and contains what appear to be **real**
  `GEMINI_API_KEY`, `TWILIO_ACCOUNT_SID`, and `TWILIO_AUTH_TOKEN`. The repo's
  `.gitignore` (both root and `backend/`) lists `*.env` / `.env`, so this should ideally
  be rotated and removed from history. Treat these as compromised; do not expose further.
- **CORS is open (`*`)** and **no authentication** exists on any endpoint — any caller can
  read/write any business's data by guessing `business_id`. Not production-safe.
- **No input sanitization** beyond Pydantic models; raw_text is stored verbatim.

---

## 19. Glossary / Conventions

- **Agent:** a module in `backend/agents/` that wraps one LLM prompt and returns parsed JSON.
- **Business:** the MSME tenant (top-level entity). Currently single-tenant in practice.
- **Contact:** a customer or supplier of a business.
- **Invoice:** receivable (money owed TO business) or payable (business owes).
- **Transaction:** a single cash movement (inflow/outflow) with method + category.
- **RawEvent:** intended raw-input log; currently unused.
- **Metrics:** the dict produced by `compute_business_metrics` (feeds insights/forecast/pitchdeck).
- **Mock fallback:** hardcoded data returned by some agents/routers/frontend when the LLM
  or backend is unavailable, so demos always render something.

---

## 20. Suggested Next Steps (not yet done)

1. Fix `compute_business_metrics` NameError (bug #1) — unblocks 4 endpoints.
2. Wire `parse_and_save_transaction` into an ingest router (or add a persistent ingest path + RawEvent writes).
3. Implement the empty `services/` and `utils/` placeholders (invoice status recompute, OCR, parsing helpers, scheduler).
4. Align frontend/backend field names (bugs #4, #5).
5. Remove duplicate root `package.json`; add real backend tests in `tests/`.
6. Add auth + tighten CORS; rotate/remove committed secrets.
7. Implement `workers/` if any scheduled/autonomous behavior is desired (e.g. auto reminders for overdue invoices).
8. Decide on a real forecasting method (stats model) vs LLM-only explanation.
```

import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session, select, text
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from config import settings
from db import init_db, engine
from models.business import Business
from utils.logger import get_logger
from routers import (
    ingest, cashflow, actions, insights, business, pitchdeck,
    enrichment, risk, forecast, reports, webhooks, auth, upload,
    research, verification, ai_usage, jobs,
)
from workers.jobs import recover_pending_jobs, stop_worker
from workers.scheduler import start_scheduler, stop_scheduler

logger = get_logger(__name__)

# Rate limiter (keyed by client IP); disabled in tests
limiter = Limiter(key_func=get_remote_address, enabled=settings.RATE_LIMIT_ENABLED)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.AUTO_SEED:
        with Session(engine) as session:
            existing_business = session.exec(select(Business)).first()
            if not existing_business:
                logger.info("No businesses found; seeding demo data (AUTO_SEED enabled).")
                from seed_db import seed_data
                seed_data()
            else:
                logger.info("Database already has data; skipping auto-seed.")
    if settings.EMBEDDED_WORKER_ENABLED:
        recover_pending_jobs()
        start_scheduler(interval_seconds=300)
    yield
    stop_scheduler()
    stop_worker()


app = FastAPI(
    title="Verity API",
    description="Verity — Digital Munshi AI financial management API for Indian MSMEs.",
    version="1.1.0",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS — restricted to explicit origins (never "*" with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if settings.ENVIRONMENT == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    req_id = getattr(request.state, "request_id", uuid.uuid4().hex)
    logger.error(f"Unhandled error request_id={req_id} path={request.url.path} error={type(exc).__name__}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred.", "request_id": req_id},
    )


@app.get("/", tags=["Health"])
def read_root():
    return {"message": "Welcome to Verity API"}


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint that verifies database connectivity."""
    try:
        with Session(engine) as session:
            session.exec(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception:
        logger.exception("Health check failed")
        return {"status": "unhealthy", "database": "error"}


# Register routes
app.include_router(auth.router)
app.include_router(business.router, prefix="/business", tags=["Business"])
app.include_router(ingest.router, prefix="/ingest", tags=["Ingest"])
app.include_router(upload.router, prefix="/upload", tags=["Upload"])
app.include_router(jobs.router, prefix="/jobs", tags=["Jobs"])
app.include_router(enrichment.router, prefix="/enrichment", tags=["Enrichment"])
app.include_router(risk.router, prefix="/risk", tags=["Risk"])
app.include_router(insights.router, prefix="/insights", tags=["Insights"])
app.include_router(actions.router, prefix="/actions", tags=["Actions"])
app.include_router(forecast.router, prefix="/forecast", tags=["Forecast"])
app.include_router(reports.router, prefix="/reports", tags=["Reports"])
app.include_router(pitchdeck.router, prefix="/pitchdeck", tags=["Pitchdeck"])
app.include_router(cashflow.router, prefix="/cashflow", tags=["Cashflow"])
app.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])
app.include_router(research.router, prefix="/research", tags=["Research"])
app.include_router(verification.router, prefix="/verification", tags=["Verification"])
app.include_router(ai_usage.router, prefix="/ai", tags=["AI"])

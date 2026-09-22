from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select, text
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from config import settings
from db import init_db, engine
from models.business import Business
from utils.logger import get_logger
from routers import ingest, cashflow, actions, insights, business, pitchdeck, enrichment, risk, forecast, reports, webhooks, auth, upload, research, verification, ai_usage

logger = get_logger(__name__)

# Rate limiter (keyed by client IP); disabled in tests
limiter = Limiter(key_func=get_remote_address, enabled=settings.RATE_LIMIT_ENABLED)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # init_db() creates tables if they don't exist.
    # In production, prefer running: alembic upgrade head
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
    yield


app = FastAPI(title="Verity API", version="1.0.0", lifespan=lifespan)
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


# Security headers middleware
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if settings.ENVIRONMENT == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

@app.get("/")
def read_root():
    return {"message": "Welcome to Verity API"}

@app.get("/health")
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
app.include_router(business.router, prefix="/business", tags=["Business"])
app.include_router(ingest.router, prefix="/ingest", tags=["Ingest"])
app.include_router(upload.router, prefix="/upload", tags=["Upload"])
app.include_router(enrichment.router, prefix="/enrichment", tags=["Enrichment"])
app.include_router(risk.router, prefix="/risk", tags=["Risk"])
app.include_router(insights.router, prefix="/insights", tags=["Insights"])
app.include_router(actions.router, prefix="/actions", tags=["Actions"])
app.include_router(forecast.router, prefix="/forecast", tags=["Forecast"])
app.include_router(reports.router, prefix="/reports", tags=["Reports"])
app.include_router(pitchdeck.router, prefix="/pitchdeck", tags=["Pitchdeck"])
app.include_router(cashflow.router, prefix="/cashflow", tags=["Cashflow"])
app.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])
app.include_router(auth.router)
app.include_router(research.router, prefix="/research", tags=["Research"])
app.include_router(verification.router, prefix="/verification", tags=["Verification"])
app.include_router(ai_usage.router, prefix="/ai", tags=["AI"])


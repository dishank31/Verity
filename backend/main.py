from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select, text

from config import settings
from db import init_db, engine
from models.business import Business
from seed_db import seed_data
from routers import ingest, cashflow, actions, insights, business, pitchdeck, enrichment, risk, forecast, reports, webhooks, auth, upload, research

app = FastAPI(title="Verity API", version="1.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    # init_db() creates tables if they don't exist.
    # In production, prefer running: alembic upgrade head
    init_db()
    with Session(engine) as session:
        existing_business = session.exec(select(Business)).first()
        if not existing_business:
            print("No business found. Auto-seeding database for ephemeral deployment...")
            seed_data()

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
    except Exception as e:
        return {"status": "unhealthy", "database": str(e)}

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


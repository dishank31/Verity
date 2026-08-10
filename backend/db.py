from sqlmodel import SQLModel, create_engine, Session
try:
    from config import settings
except ImportError:
    from .config import settings

# PostgreSQL connection pool configuration
engine = create_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,        # Verify connections before use (handles dropped connections)
    pool_recycle=300,           # Recycle connections after 5 minutes (important for Supabase pooler)
)

def init_db():
    """Create all tables from SQLModel metadata.
    Used as a fallback when Alembic migrations haven't been run.
    In production, prefer: alembic upgrade head
    """
    from models import business, contact, invoice, transaction, raw_event, user, auth_session
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session

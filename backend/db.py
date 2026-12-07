from sqlmodel import SQLModel, create_engine, Session
try:
    from config import settings
except ImportError:
    from .config import settings

is_sqlite = settings.DATABASE_URL.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}
pool_kwargs = {} if is_sqlite else {"pool_size": 5, "max_overflow": 10, "pool_recycle": 300}

# Database engine configuration
engine = create_engine(
    settings.DATABASE_URL,
    echo=False,
    connect_args=connect_args,
    pool_pre_ping=True,
    **pool_kwargs
)

def init_db():
    """Create all tables from SQLModel metadata.
    Used as a fallback when Alembic migrations haven't been run.
    In production, prefer: alembic upgrade head
    """
    from models import business, contact, invoice, transaction, raw_event, user, auth_session, ai_cache, background_job
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session

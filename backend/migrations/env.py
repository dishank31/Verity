"""Alembic environment configuration for Verity.

Reads DATABASE_URL from the existing config.py Settings
so there is a single source of truth for the connection string.
"""

from logging.config import fileConfig
from sqlalchemy import create_engine, pool
from alembic import context

# Import all SQLModel models so metadata is populated
from sqlmodel import SQLModel
from models import business, contact, invoice, transaction, raw_event, user, auth_session, ai_cache, background_job
from config import settings

# Alembic Config object
config = context.config

# Set up loggers from the config file
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Target metadata for autogenerate support
target_metadata = SQLModel.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    Generates SQL script without connecting to the database.
    """
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    Creates engine directly from settings.DATABASE_URL to avoid
    configparser interpolation issues with special characters
    (e.g. % in Supabase passwords).
    """
    connectable = create_engine(
        settings.DATABASE_URL,
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

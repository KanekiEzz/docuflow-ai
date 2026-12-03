from sqlalchemy import Engine, create_engine

from docuflow.config.settings import settings


def create_sqlalchemy_engine() -> Engine:
    """Create the SQLAlchemy engine for application data persistence."""
    return create_engine(
        settings.sqlalchemy_database_url,
        pool_size=settings.sqlalchemy_pool_size,
        max_overflow=settings.sqlalchemy_max_overflow,
        pool_timeout=settings.sqlalchemy_pool_timeout_seconds,
        pool_pre_ping=True,
    )

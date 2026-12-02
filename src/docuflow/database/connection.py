from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from docuflow.config.settings import settings


def create_connection_pool() -> ConnectionPool:
    """Create a PostgreSQL connection pool."""
    return ConnectionPool(
        conninfo=settings.database_url,
        min_size=settings.postgres_pool_min_size,
        max_size=settings.postgres_pool_max_size,
        kwargs={
            "autocommit": True,
            "row_factory": dict_row,
        },
        open=False,
    )

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg_pool import ConnectionPool


def create_checkpointer(pool: ConnectionPool) -> PostgresSaver:
    """Create a LangGraph PostgreSQL checkpointer."""
    return PostgresSaver(pool)

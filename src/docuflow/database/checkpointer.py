from psycopg_pool import ConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver


def create_checkpointer(pool: ConnectionPool) -> PostgresSaver:
    """Create a LangGraph PostgreSQL checkpointer."""
    return PostgresSaver(pool)

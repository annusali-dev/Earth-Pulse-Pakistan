import psycopg

from app.config.settings import settings


def get_connection() -> psycopg.Connection:
    """Open a connection. Use as `with get_connection() as conn:` (commits on success)."""
    return psycopg.connect(host=settings.postgres_host, port=settings.postgres_port,
                           dbname=settings.postgres_db, user=settings.postgres_user,
                           password=settings.postgres_password, connect_timeout=5)

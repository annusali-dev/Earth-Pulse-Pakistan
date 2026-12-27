"""Phase 1 test: can a container reach PostgreSQL, RabbitMQ and Redis?"""
import psycopg
import redis

from app.config.settings import settings
from app.messaging.topology import connect


def check_postgres() -> None:
    with psycopg.connect(host=settings.postgres_host, port=settings.postgres_port,
                         dbname=settings.postgres_db, user=settings.postgres_user,
                         password=settings.postgres_password, connect_timeout=5) as conn:
        count = conn.execute("SELECT count(*) FROM information_schema.tables "
                             "WHERE table_schema = 'public'").fetchone()[0]
        if count < 8:
            raise RuntimeError(f"only {count} of 8 tables exist")


def check_rabbitmq() -> None:
    connect().close()


def check_redis() -> None:
    redis.Redis(host=settings.redis_host, port=settings.redis_port,
                socket_connect_timeout=5).ping()


if __name__ == "__main__":
    failed = False
    for name, check in (("PostgreSQL", check_postgres), ("RabbitMQ", check_rabbitmq),
                        ("Redis", check_redis)):
        try:
            check()
            print(f"OK    {name}")
        except Exception as error:
            failed = True
            print(f"FAIL  {name}: {error}")
    raise SystemExit(1 if failed else 0)

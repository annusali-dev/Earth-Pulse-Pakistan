import logging

import httpx
import pika
import psycopg
import redis
from fastapi import APIRouter

from app.api.dependencies import run
from app.api.websocket import manager
from app.config.settings import settings
from app.database.connection import get_connection
from app.messaging.redis_client import get_redis
from app.messaging.topology import DLQ, QUEUE, connect

log = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/")
def root():
    return {"project": "EarthPulse Pakistan", "status": "running",
            "docs": "/docs", "websocket": "/ws/live", "services": "/health/services"}


@router.get("/health")
def health():
    return {"status": "ok"}


def _up(check) -> str:
    try:
        check()
        return "up"
    except Exception as exc:
        log.warning("Service check failed: %s", type(exc).__name__)
        return "down"


def _postgres():
    with get_connection() as conn:
        conn.execute("SELECT 1")


def _rabbit():
    connect().close()


@router.get("/health/services")
def services():
    return {"postgres": _up(_postgres), "rabbitmq": _up(_rabbit), "redis": _up(get_redis().ping)}


def _queue_messages(name: str) -> int | None:
    try:
        reply = httpx.get(f"http://{settings.rabbitmq_host}:15672/api/queues/%2F/{name}", timeout=3,
                          auth=(settings.rabbitmq_user, settings.rabbitmq_password))
        return reply.json()["messages"] if reply.status_code == 200 else None
    except Exception:
        return None


@router.get("/api/system")
def system():
    """Pipeline status for the dashboard. Each part is optional if its service is down."""
    try:
        batches = {r["status"]: r["n"] for r in run("SELECT status, count(*) AS n FROM batches GROUP BY status")}
        ingestion = run("SELECT DISTINCT ON (source) source, status, records_collected, completed_at, error_message "
                        "FROM ingestion_logs ORDER BY source, started_at DESC")
        errors = run("SELECT count(*) AS n FROM processing_logs WHERE status IN ('retry', 'dead_lettered') "
                     "AND processed_at > now() - interval '1 hour'")[0]["n"]
        workers = run("SELECT count(DISTINCT worker_identifier) AS n FROM processing_logs "
                      "WHERE processed_at > now() - interval '10 minutes'")[0]["n"]
    except Exception:
        batches, ingestion, errors, workers = None, None, None, None
    return {"batches": batches, "latest_ingestion": ingestion, "processing_errors_last_hour": errors,
            "active_workers_last_10_min": workers, "queue_depth": _queue_messages(QUEUE),
            "dlq_count": _queue_messages(DLQ), "websocket_clients": len(manager.clients)}

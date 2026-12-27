"""Failure handling: attempt 1 and 2 go to a delay queue, attempt 3 goes to the DLQ."""
import json
import logging
from datetime import datetime, timezone

import pika

from app.config.settings import settings
from app.messaging.topology import DLX, RETRY_QUEUE
from app.monitoring import metrics

log = logging.getLogger(__name__)


def fail_message(channel, body: bytes, message: dict | None, attempt: int, error: str) -> str:
    """Publishes the failed batch somewhere safe and returns 'retry' or 'dlq'.
    The caller acknowledges the original only after this returns. If publishing fails, an
    exception escapes, the original stays unacknowledged and RabbitMQ redelivers it."""
    source = (message or {}).get("source", "unknown")
    if attempt < settings.max_attempts:
        new_body = body
        if message is not None:
            message["attempt"] = attempt + 1
            new_body = json.dumps(message).encode()
        channel.basic_publish("", RETRY_QUEUE, new_body, pika.BasicProperties(
            delivery_mode=2, headers={"attempt": attempt + 1}))
        metrics.RETRIES.labels(source).inc()
        log.warning("Attempt %d failed (%s). Retry in %ds as attempt %d", attempt, error,
                    settings.retry_delay_seconds, attempt + 1)
        return "retry"
    dead = {"original": message if message is not None else body.decode(errors="replace"),
            "error": error, "failed_at": datetime.now(timezone.utc).isoformat(), "attempts": attempt}
    channel.basic_publish(DLX, "", json.dumps(dead).encode(), pika.BasicProperties(
        delivery_mode=2, content_type="application/json"))
    metrics.DLQ_MESSAGES.labels(source).inc()
    log.error("Attempt %d failed (%s). Sent to the dead-letter queue", attempt, error)
    return "dlq"

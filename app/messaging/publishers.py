"""Builds and publishes one queue message per batch."""
import json
import logging

import pika

from app.messaging.topology import EXCHANGE

log = logging.getLogger(__name__)

CATEGORY = {"firms": "fire", "usgs": "earthquake", "gdacs": "disaster",
            "openweather": "weather_air_quality", "csv": "csv"}


def publish_batch(channel, source: str, raw_path: str, batch_id: str,
                  collected_at: str, record_count: int) -> dict:
    """The channel must have confirm_delivery() on, so a lost publish raises an error."""
    message = {"batch_id": batch_id, "source": source, "category": CATEGORY[source],
               "raw_path": raw_path, "collected_at": collected_at,
               "record_count": record_count, "attempt": 1}
    channel.basic_publish(
        EXCHANGE, f"earthpulse.source.{source}", json.dumps(message).encode(),
        pika.BasicProperties(delivery_mode=2, content_type="application/json",
                             headers={"attempt": 1}),
        mandatory=True)
    log.info("Published batch %s (%s, %d records)", batch_id, source, record_count)
    return message


# ---------------- Redis Pub/Sub (after a successful database commit) ----------------
from datetime import datetime, timezone  # noqa: E402

import redis as redis_lib  # noqa: E402

from app.messaging.redis_client import get_redis  # noqa: E402
from app.monitoring import metrics  # noqa: E402

REDIS_CHANNELS = {"fire": "earthpulse.fires", "earthquake": "earthpulse.earthquakes",
                  "disaster": "earthpulse.disasters", "weather": "earthpulse.weather",
                  "air_quality": "earthpulse.air_quality"}
SYSTEM_CHANNEL = "earthpulse.system"


def publish_event(channel: str, payload: dict) -> bool:
    """Redis is only for live updates. A failure is logged and counted, never raised."""
    try:
        get_redis().publish(channel, json.dumps(payload))
        metrics.REDIS_PUBLISH.labels(channel).inc()
        return True
    except redis_lib.RedisError as exc:
        metrics.REDIS_PUBLISH_ERRORS.inc()
        log.warning("Redis publish failed (%s)", type(exc).__name__)
        return False


def publish_updates(rows: list[dict]) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for index, row in enumerate(rows):
        ok = publish_event(REDIS_CHANNELS[row["category"]], {
            "category": row["category"], "source": row["source"], "record_id": row["source_id"],
            "data": row["data"], "event_time": row["event_time"],
            "update_type": row["update_type"], "published_at": now})
        if not ok:  # Redis is down: do not wait on every remaining record
            skipped = len(rows) - index - 1
            metrics.REDIS_PUBLISH_ERRORS.inc(skipped)
            log.warning("Redis unavailable, skipped %d more live updates (data is safe in PostgreSQL)", skipped)
            return
    if rows:
        log.info("Published %d Redis updates", len(rows))

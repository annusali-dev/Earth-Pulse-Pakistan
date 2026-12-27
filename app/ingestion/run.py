"""One ingestion run, started by cron. Collects every source that is due, stages the raw
response, publishes one queue message per batch, then exits."""
import fcntl
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.config.logging_config import setup_logging
from app.config.settings import settings
from app.database.repositories import log_ingestion, set_batch_status
from app.ingestion import (csv_ingestion, firms_ingestion, gdacs_ingestion,
                           openweather_ingestion, usgs_ingestion)
from app.ingestion.raw_staging import save_raw
from app.ingestion.state import load_state, save_state
from app.messaging.publishers import publish_batch
from app.messaging.topology import connect
from app.monitoring.metrics import IngestionMetrics
from app.monitoring.pushgateway import push

log = logging.getLogger("ingestor")

# source -> (collect function, minimum minutes between runs)
SOURCES = {
    "firms": (firms_ingestion.collect, lambda: settings.firms_interval_minutes),
    "usgs": (usgs_ingestion.collect, lambda: settings.usgs_interval_minutes),
    "gdacs": (gdacs_ingestion.collect, lambda: settings.gdacs_interval_minutes),
    "openweather": (openweather_ingestion.collect, lambda: settings.openweather_interval_minutes),
    "csv": (csv_ingestion.collect, lambda: 0),
}


def is_due(state: dict, source: str, minutes: int) -> bool:
    last = state["last_success"].get(source)
    if not last:
        return True
    return datetime.now(timezone.utc) - datetime.fromisoformat(last) >= timedelta(minutes=minutes)


def run_source(source: str, collect, channel, state: dict) -> None:
    metrics = IngestionMetrics()
    started = datetime.now(timezone.utc)
    clock = time.monotonic()
    status, error, total = "success", None, 0
    try:
        for item in collect(state):
            batch_id, path, collected_at = save_raw(item)
            set_batch_status(batch_id, source, path, "pending")  # skipped if the database is down
            publish_batch(channel, source, path, batch_id, collected_at, item.record_count)
            if item.file_hash:
                state["csv_imported"][item.file_hash] = item.filename  # only after the hand-over
            total += item.record_count
            metrics.records.labels(source).inc(item.record_count)
            save_state(state)
        state["last_success"][source] = datetime.now(timezone.utc).isoformat()
    except Exception as exc:
        status, error = "failed", f"{type(exc).__name__}: {exc}"
        metrics.errors.labels(source).inc()
        log.error("Ingestion of %s failed: %s", source, error)
    finally:
        metrics.runs.labels(source, status).inc()
        metrics.duration.labels(source).observe(time.monotonic() - clock)
        log_ingestion(source, started, datetime.now(timezone.utc), total, status, error)
        push(metrics, source)
        save_state(state)
    log.info("Source %s finished: %s, %d records", source, status, total)


def main() -> None:
    setup_logging()
    lock_path = Path(settings.data_dir) / "raw" / ".ingest.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = open(lock_path, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log.warning("Previous ingestion run is still going, skipping this one")
        return
    state = load_state()
    due = {
        name: fn
        for name, (fn, minutes) in SOURCES.items()
        if is_due(state, name, minutes())
        and not (
            (name == "firms" and not settings.firms_api_key)
            or (name == "openweather" and not settings.openweathermap_api_key)
        )
    }
    if not due:
        log.info("No source is due")
        return
    try:
        connection = connect()
    except Exception as exc:
        raise SystemExit(f"RabbitMQ unavailable ({type(exc).__name__}); nothing collected")
    channel = connection.channel()
    channel.confirm_delivery()
    for name, fn in due.items():
        run_source(name, fn, channel, state)
    connection.close()


if __name__ == "__main__":
    main()

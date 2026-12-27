"""One processing worker. Run several copies; RabbitMQ gives each batch to exactly one."""
import json
import logging
import socket
import time
from pathlib import Path

from prometheus_client import start_http_server

from app.config.logging_config import setup_logging
from app.config.settings import settings
from app.database.repositories import log_processing, set_batch_status
from app.messaging.publishers import SYSTEM_CHANNEL, publish_event
from app.messaging.topology import QUEUE, connect, declare
from app.monitoring import metrics
from app.processing.pipeline import process_wrapper
from app.workers.retry_handler import fail_message
from app.workers.store import StoreUnavailable, store_records

log = logging.getLogger("worker")
WORKER_ID = socket.gethostname()


def load_raw(raw_path: str) -> dict:
    with open(Path(settings.data_dir) / raw_path, encoding="utf-8") as handle:
        return json.load(handle)


def store_when_ready(connection, records: list[dict]) -> list[dict]:
    """If the database is down, wait here (message stays unacknowledged, attempt not used)."""
    while True:
        try:
            return store_records(records)
        except StoreUnavailable:
            log.warning("Database unavailable, waiting 5s (message stays unacknowledged)")
            connection.sleep(5)


def handle(connection, channel, method, props, body: bytes) -> None:
    clock = time.monotonic()
    try:
        message = json.loads(body)
        message = message if isinstance(message, dict) else None
    except ValueError:
        message = None
    attempt = int((props.headers or {}).get("attempt") or (message or {}).get("attempt") or 1)
    source = (message or {}).get("source", "unknown")
    batch_id = (message or {}).get("batch_id", "unknown")
    metrics.MESSAGES_RECEIVED.labels(source).inc()
    metrics.WORKER_BUSY.set(1)
    try:
        if message is None:
            raise ValueError("message body is not a valid JSON object")
        log.info("Batch %s (%s) attempt %d started", batch_id, source, attempt)
        set_batch_status(batch_id, source, message["raw_path"], "processing")
        time.sleep(settings.processing_delay_seconds)
        result = process_wrapper(load_raw(message["raw_path"]))
        for item in result.rejected[:20]:  # first 20 rejections are kept in processing_logs
            log_processing(source, item["kind"], WORKER_ID, attempt, "rejected", item["error"])
        metrics.RECORDS_REJECTED.labels(source).inc(len(result.rejected))
        stored = store_when_ready(connection, result.records)
        for record in stored:
            metrics.ROWS_WRITTEN.labels(record["category"]).inc()
        set_batch_status(batch_id, source, message["raw_path"], "done")
        log_processing(source, batch_id, WORKER_ID, attempt, "processed")
        metrics.MESSAGES_PROCESSED.labels(source).inc()
        publish_event(SYSTEM_CHANNEL, {"event": "batch_done", "batch_id": batch_id, "source": source,
                                       "valid": len(result.records), "stored": len(stored),
                                       "rejected": len(result.rejected)})
        log.info("Batch %s done: %d valid, %d stored, summary %s", batch_id, len(result.records),
                 len(stored), result.summary)
        channel.basic_ack(method.delivery_tag)  # only now: everything above succeeded
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        metrics.MESSAGES_FAILED.labels(source).inc()
        outcome = fail_message(channel, body, message, attempt, error)
        if outcome == "dlq":
            set_batch_status(batch_id, source, (message or {}).get("raw_path", ""), "failed")
        log_processing(source, batch_id, WORKER_ID, attempt,
                       "retry" if outcome == "retry" else "dead_lettered", error)
        channel.basic_ack(method.delivery_tag)  # the copy is safe in the retry queue or DLQ
    finally:
        metrics.WORKER_BUSY.set(0)
        metrics.PROCESSING_SECONDS.observe(time.monotonic() - clock)


def main() -> None:
    setup_logging()
    start_http_server(8000)  # Prometheus scrapes /metrics here
    for attempt in range(1, 11):
        try:
            connection = connect()
            break
        except Exception as exc:
            log.warning("RabbitMQ not ready (%s), try %d/10", type(exc).__name__, attempt)
            time.sleep(3)
    else:
        raise SystemExit("RabbitMQ unavailable")
    channel = connection.channel()
    channel.confirm_delivery()
    declare(channel)
    channel.basic_qos(prefetch_count=1)  # one batch at a time per worker
    channel.basic_consume(QUEUE, lambda ch, m, p, b: handle(connection, ch, m, p, b))
    metrics.WORKER_ACTIVE.set(1)
    log.info("Worker %s started, waiting for batches", WORKER_ID)
    channel.start_consuming()


if __name__ == "__main__":
    main()

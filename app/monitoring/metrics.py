"""Prometheus metrics. Worker metrics are scraped directly from each worker's /metrics.
Ingestion runs are short-lived, so they use their own registry and are pushed (pushgateway.py)."""
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

# ----- worker (default registry, exposed by start_http_server) -----
MESSAGES_RECEIVED = Counter("earthpulse_messages_received_total", "Batches received", ["source"])
MESSAGES_PROCESSED = Counter("earthpulse_messages_processed_total", "Batches processed OK", ["source"])
MESSAGES_FAILED = Counter("earthpulse_messages_failed_total", "Failed processing attempts", ["source"])
PROCESSING_SECONDS = Histogram("earthpulse_processing_duration_seconds", "Time to process one batch")
WORKER_ACTIVE = Gauge("earthpulse_worker_active", "1 while the worker is running")
WORKER_BUSY = Gauge("earthpulse_worker_busy", "1 while the worker is processing a batch")
RETRIES = Counter("earthpulse_message_retries_total", "Batches sent for another attempt", ["source"])
DLQ_MESSAGES = Counter("earthpulse_dlq_messages_total", "Batches sent to the DLQ", ["source"])
ROWS_WRITTEN = Counter("earthpulse_rows_written_total", "Records written by workers", ["category"])
RECORDS_REJECTED = Counter("earthpulse_records_rejected_total", "Records that failed validation", ["source"])


class IngestionMetrics:
    """A fresh registry for one ingestion run of one source."""

    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        self.runs = Counter("earthpulse_ingestion_runs_total", "Ingestion runs",
                            ["source", "status"], registry=self.registry)
        self.records = Counter("earthpulse_ingestion_records_total", "Records collected",
                               ["source"], registry=self.registry)
        self.errors = Counter("earthpulse_ingestion_errors_total", "Ingestion errors",
                              ["source"], registry=self.registry)
        self.duration = Histogram("earthpulse_ingestion_duration_seconds", "Run duration",
                                  ["source"], registry=self.registry)


# ----- database, redis, websockets (used by workers and the API) -----
DATABASE_UP = Gauge("earthpulse_database_up", "1 if the last database call worked")
DATABASE_OPERATIONS = Counter("earthpulse_database_operations_total", "Database operations", ["operation"])
DATABASE_ERRORS = Counter("earthpulse_database_errors_total", "Database errors", ["operation"])
REDIS_PUBLISH = Counter("earthpulse_redis_publish_total", "Redis messages published", ["channel"])
REDIS_PUBLISH_ERRORS = Counter("earthpulse_redis_publish_errors_total", "Redis publish errors")
WEBSOCKET_CONNECTIONS = Gauge("earthpulse_websocket_connections_active", "Open WebSocket clients")
WEBSOCKET_MESSAGES = Counter("earthpulse_websocket_messages_sent_total", "Messages sent to WebSocket clients")

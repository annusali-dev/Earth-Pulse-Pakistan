"""Bookkeeping writes (batches and logs). A database outage must never stop the pipeline,
so these functions log a warning and return False instead of raising."""
import logging
from datetime import datetime

from app.database.connection import get_connection

log = logging.getLogger(__name__)


def _run(sql: str, params: tuple) -> bool:
    try:
        with get_connection() as conn:
            conn.execute(sql, params)
        return True
    except Exception as exc:
        log.warning("Database write skipped (%s): %s", type(exc).__name__, exc)
        return False


def set_batch_status(batch_id: str, source: str, file_path: str, status: str) -> bool:
    return _run(
        "INSERT INTO batches (batch_id, source, file_path, status) VALUES (%s::uuid, %s, %s, %s) "
        "ON CONFLICT (batch_id) DO UPDATE SET status = EXCLUDED.status, updated_at = now()",
        (batch_id, source, file_path, status))


def log_ingestion(source: str, started_at: datetime, completed_at: datetime,
                  records: int, status: str, error: str | None) -> bool:
    return _run(
        "INSERT INTO ingestion_logs (source, started_at, completed_at, records_collected, status, "
        "error_message) VALUES (%s, %s, %s, %s, %s, %s)",
        (source, started_at, completed_at, records, status, error))


def log_processing(source: str, record_identifier: str, worker: str, attempt: int,
                   status: str, error: str | None = None) -> bool:
    return _run(
        "INSERT INTO processing_logs (source, record_identifier, worker_identifier, attempt_count, "
        "status, error_message) VALUES (%s, %s, %s, %s, %s, %s)",
        (source, record_identifier, worker, attempt, status, error))


# ---------------- idempotent upserts for processed records ----------------
from app.monitoring import metrics  # noqa: E402

# category -> (table, columns, conflict key, rule when the record already exists)
TABLES = {
    "fire": ("fire_events", ["source_id", "latitude", "longitude", "brightness", "confidence", "frp",
                             "satellite", "instrument", "acquisition_time", "daynight"], "source_id", "keep"),
    "earthquake": ("earthquake_events", ["source_id", "magnitude", "magnitude_type", "depth_km", "latitude",
                                         "longitude", "location", "occurred_at", "event_url"], "source_id", "update"),
    "disaster": ("disaster_events", ["source_id", "disaster_type", "event_name", "alert_level", "country",
                                     "latitude", "longitude", "start_time", "end_time", "description",
                                     "source_url"], "source_id", "update"),
    "weather": ("weather_observations", ["city", "latitude", "longitude", "temperature_c", "feels_like_c",
                                         "humidity", "pressure", "wind_speed_ms", "wind_direction",
                                         "weather_description", "cloud_coverage", "observed_at"],
                "city, observed_at", "keep"),
    "air_quality": ("air_quality_observations", ["city", "latitude", "longitude", "aqi", "aqi_level", "pm25",
                                                 "pm10", "co", "no2", "so2", "o3", "observed_at"],
                    "city, observed_at", "keep"),
}


def build_upsert_sql(category: str) -> str:
    """Only constant table and column names are put into the SQL text; values are parameters.
    keep   = an existing row is left unchanged (fire detections and observations never change).
    update = an existing row is updated, but only if a value really changed (latest data wins)."""
    table, columns, key, rule = TABLES[category]
    sql = (f"INSERT INTO {table} ({', '.join(columns)}) "
           f"VALUES ({', '.join(f'%({c})s' for c in columns)}) ON CONFLICT ({key}) ")
    if rule == "keep":
        return sql + "DO NOTHING RETURNING true AS inserted"
    changing = [c for c in columns if c != "source_id"]
    old = ", ".join(f"{table}.{c}" for c in changing)
    new = ", ".join(f"EXCLUDED.{c}" for c in changing)
    sets = ", ".join(f"{c} = EXCLUDED.{c}" for c in changing)
    return (sql + f"DO UPDATE SET {sets}, updated_at = now() WHERE ({old}) IS DISTINCT FROM ({new}) "
            "RETURNING (xmax = 0) AS inserted")


SQL = {category: build_upsert_sql(category) for category in TABLES}


def upsert_records(records: list[dict]) -> list[dict]:
    """Writes a whole batch in ONE transaction. Returns only the records that were really
    inserted or changed (each with an update_type), so unchanged replays publish nothing."""
    changed: list[dict] = []
    try:
        with get_connection() as conn:  # commits at the end, rolls back on any error
            for record in records:
                columns = TABLES[record["category"]][1]
                params = {c: record["data"].get(c) for c in columns}
                row = conn.execute(SQL[record["category"]], params).fetchone()
                if row is not None:
                    changed.append({**record, "update_type": "insert" if row[0] else "update"})
        metrics.DATABASE_UP.set(1)
        metrics.DATABASE_OPERATIONS.labels("upsert").inc(len(records))
        log.info("Database upsert completed: %d records, %d inserted or updated", len(records), len(changed))
        return changed
    except Exception:
        metrics.DATABASE_ERRORS.labels("upsert").inc()
        metrics.DATABASE_UP.set(0)
        raise

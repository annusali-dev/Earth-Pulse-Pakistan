"""CSV inbox: picks up new files, checks the header, never deletes the original.

CSV schema (header names are case-insensitive, UTF-8, comma separated)
  required : category, timestamp, latitude, longitude
  optional : record_id, city, location, magnitude, depth, depth_unit, brightness,
             confidence, frp, disaster_type, event_name, alert_level, description,
             temperature, temperature_unit, humidity, pressure, wind_speed,
             wind_speed_unit, pm25, pm10, aqi
  category : fire | earthquake | disaster | weather | air_quality
  timestamp: ISO 8601, e.g. 2026-12-23T10:30:00Z (no timezone = UTC)
  latitude/longitude: decimal degrees, e.g. 31.5204 and 74.3587
  units    : temperature c|f|k (default c), wind_speed ms|kmh|mph (default ms),
             depth km|m|mi (default km). pressure hPa. aqi on the 1-5 scale.
  weather and air_quality rows need `city` (one of the five supported cities).
"""
import csv
import hashlib
import io
import logging
from pathlib import Path

from app.config.settings import settings
from app.ingestion.raw_staging import Collected

log = logging.getLogger(__name__)
REQUIRED = {"category", "timestamp", "latitude", "longitude"}


def collect(state: dict) -> list[Collected]:
    inbox = Path(settings.data_dir) / "csv_inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    found: list[Collected] = []
    for path in sorted(inbox.glob("*.csv")):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest in state["csv_imported"] or digest in state["csv_rejected"]:
            continue  # same file already handled
        text = raw.decode("utf-8-sig", errors="replace")
        reader = csv.reader(io.StringIO(text))
        header = {h.strip().lower() for h in next(reader, [])}
        missing = REQUIRED - header
        if missing:
            log.error("MALFORMED CSV %s: missing header(s) %s", path.name, sorted(missing))
            state["csv_rejected"][digest] = f"{path.name}: missing {sorted(missing)}"
            continue
        rows = sum(1 for row in reader if any(cell.strip() for cell in row))
        found.append(Collected("csv", rows, payload_text=text, filename=path.name, file_hash=digest,
                               request={"filename": path.name, "sha256": digest}))
    return found

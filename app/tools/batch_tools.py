"""Demo helpers (clearly test data, never real API data).
  python -m app.tools.batch_tools bad          send a broken batch -> 3 attempts -> DLQ
  python -m app.tools.batch_tools burst 50     queue 50 copies of the newest real batch
  python -m app.tools.batch_tools replay ID    publish an existing staged batch again"""
import argparse
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config.settings import settings
from app.messaging.publishers import publish_batch
from app.messaging.topology import connect

RAW = Path(settings.data_dir) / "raw"
SOURCES = ("firms", "usgs", "gdacs", "openweather", "csv")


def _publish(channel, source: str, path: Path, batch_id: str) -> None:
    relative = path.relative_to(settings.data_dir).as_posix()
    publish_batch(channel, source, relative, batch_id, datetime.now(timezone.utc).isoformat(), 0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["bad", "burst", "replay"])
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    connection = connect()
    channel = connection.channel()
    channel.confirm_delivery()

    if args.command == "bad":
        batch_id = str(uuid.uuid4())
        path = RAW / "test" / f"bad_{batch_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("TEST DATA - this is not valid JSON {")
        _publish(channel, "csv", path, batch_id)
    elif args.command == "burst":
        files = [f for s in SOURCES for f in (RAW / s).glob("*/*.json")]
        if not files:
            raise SystemExit("No staged batches yet. Let the ingestor run first.")
        newest = max(files, key=lambda f: f.stat().st_mtime)
        source = newest.parts[-3]
        for _ in range(int(args.value or 10)):
            batch_id = str(uuid.uuid4())
            copy = newest.with_name(f"{datetime.now(timezone.utc):%H%M%S}_{batch_id}.json")
            shutil.copy(newest, copy)
            _publish(channel, source, copy, batch_id)
    else:
        matches = list(RAW.glob(f"*/*/*_{args.value}.json"))
        if not matches:
            raise SystemExit(f"No staged file for batch {args.value}")
        source = matches[0].parts[-3]
        _publish(channel, source if source in SOURCES else "csv", matches[0], args.value)
    connection.close()


if __name__ == "__main__":
    main()

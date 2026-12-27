"""Saves every response exactly as received, before anything touches RabbitMQ."""
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config.settings import settings

log = logging.getLogger(__name__)


@dataclass
class Collected:
    source: str
    record_count: int
    payload: Any = None            # JSON responses
    payload_text: str | None = None  # CSV responses (FIRMS, CSV inbox)
    request: dict = field(default_factory=dict)  # never put API keys here
    filename: str | None = None
    file_hash: str | None = None


def save_raw(item: Collected) -> tuple[str, str, str]:
    """Returns (batch_id, path relative to data dir, collected_at). Never overwrites."""
    batch_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    relative = Path("raw") / item.source / now.strftime("%Y-%m-%d") / f"{now.strftime('%H%M%S')}_{batch_id}.json"
    full = Path(settings.data_dir) / relative
    full.parent.mkdir(parents=True, exist_ok=True)
    wrapper = {"batch_id": batch_id, "source": item.source, "collected_at": now.isoformat(),
               "request": item.request, "filename": item.filename,
               "payload": item.payload, "payload_text": item.payload_text}
    with open(full, "x", encoding="utf-8") as handle:
        json.dump(wrapper, handle)
    log.info("Raw data saved: %s", relative)
    return batch_id, relative.as_posix(), now.isoformat()

"""Small JSON file remembering when each source last succeeded and which CSVs were imported."""
import json
from pathlib import Path

from app.config.settings import settings


def _path() -> Path:
    return Path(settings.data_dir) / "raw" / ".state.json"


def load_state() -> dict:
    try:
        state = json.loads(_path().read_text())
    except (FileNotFoundError, ValueError):
        state = {}
    state.setdefault("last_success", {})
    state.setdefault("csv_imported", {})
    state.setdefault("csv_rejected", {})
    return state


def save_state(state: dict) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2))
    temp.replace(path)

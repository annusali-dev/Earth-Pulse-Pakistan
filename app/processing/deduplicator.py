"""Removes duplicates inside one batch. The database unique keys (Phase 5) remove them across batches."""
import hashlib


def fingerprint(*parts) -> str:
    """Deterministic ID for records that have no stable source ID."""
    text = "|".join("" if p is None else str(p) for p in parts)
    return hashlib.sha1(text.encode()).hexdigest()[:16]


def deduplicate(records: list[dict]) -> tuple[list[dict], int]:
    seen: dict[tuple, dict] = {}
    for record in records:
        seen.setdefault((record["category"], record["source_id"]), record)  # keep the first one
    return list(seen.values()), len(records) - len(seen)

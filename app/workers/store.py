"""Saves a processed batch to PostgreSQL, then publishes live updates to Redis."""
import logging

import psycopg

from app.database.repositories import upsert_records
from app.messaging.publishers import publish_updates

log = logging.getLogger(__name__)


class StoreUnavailable(Exception):
    """The database is down. The worker waits and tries again; this is not a failed attempt."""


def store_records(records: list[dict]) -> list[dict]:
    try:
        stored = upsert_records(records)  # one transaction; returns after the COMMIT
    except psycopg.OperationalError as exc:  # cannot connect / connection lost
        raise StoreUnavailable(str(exc)) from exc
    publish_updates(stored)  # only after a successful commit
    return stored

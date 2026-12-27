"""Integration test against the real database. Uses clearly labelled TEST records and
removes them afterwards. Run: docker compose run --rm check python -m tests.test_database"""
from app.database.connection import get_connection
from app.processing.pipeline import process_wrapper

EQ = {"id": "TEST-eq-1", "properties": {"mag": 4.4, "magType": "mb", "place": "TEST place",
      "time": 1766476800000, "url": "http://test"}, "geometry": {"coordinates": [71.0, 35.0, 10.0]}}


def count() -> int:
    with get_connection() as conn:
        return conn.execute("SELECT count(*) FROM earthquake_events WHERE source_id LIKE 'TEST-%'").fetchone()[0]


def main() -> None:
    from app.workers.store import store_records
    records = process_wrapper({"source": "usgs", "payload": {"features": [EQ]}}).records
    first = store_records(records)
    after_first = count()
    second = store_records(records)  # same record again: must not create a row or an update
    after_second = count()
    assert after_first == 1 and after_second == 1, (after_first, after_second)
    assert len(first) == 1 and first[0]["update_type"] == "insert" and second == []
    changed = [{**records[0], "data": {**records[0]["data"], "magnitude": 4.9}}]
    assert store_records(changed)[0]["update_type"] == "update"  # a real change updates
    with get_connection() as conn:
        conn.execute("DELETE FROM earthquake_events WHERE source_id LIKE 'TEST-%'")
    print("PASS idempotent upsert (insert, unchanged replay, update)")


if __name__ == "__main__":
    main()

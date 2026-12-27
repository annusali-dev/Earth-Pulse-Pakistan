"""Shared helpers for the REST routes: safe queries, pagination, date filters."""
import logging
from datetime import date
from typing import Annotated

import psycopg
from fastapi import Depends, HTTPException, Query
from psycopg.rows import dict_row

from app.database.connection import get_connection
from app.monitoring import metrics

log = logging.getLogger(__name__)


def run(sql: str, params=()) -> list[dict]:
    """Runs one parameterized read query. A database outage becomes HTTP 503."""
    try:
        with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        metrics.DATABASE_UP.set(1)
        metrics.DATABASE_OPERATIONS.labels("select").inc()
        return rows
    except psycopg.OperationalError:
        metrics.DATABASE_UP.set(0)
        metrics.DATABASE_ERRORS.labels("select").inc()
        raise HTTPException(status_code=503, detail="Database unavailable")


def common_params(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                  start_date: date | None = None, end_date: date | None = None) -> dict:
    return {"limit": limit, "offset": offset, "start_date": start_date, "end_date": end_date}


Common = Annotated[dict, Depends(common_params)]


def list_page(table: str, time_col: str, common: dict, filters: list[tuple[str, object]] = ()) -> dict:
    """`table`, `time_col` and the filter SQL fragments are constants in our own code;
    all values go in as parameters."""
    where, params = [], []
    if common["start_date"]:
        where.append(f"{time_col} >= %s")
        params.append(common["start_date"])
    if common["end_date"]:
        where.append(f"{time_col} < (%s::date + 1)")
        params.append(common["end_date"])
    for fragment, value in filters:
        if value is not None:
            where.append(fragment)
            params.append(value)
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    total = run(f"SELECT count(*) AS n FROM {table} {clause}", params)[0]["n"]
    items = run(f"SELECT * FROM {table} {clause} ORDER BY {time_col} DESC LIMIT %s OFFSET %s",
                [*params, common["limit"], common["offset"]])
    return {"total": total, "limit": common["limit"], "offset": common["offset"], "items": items}


def get_one(table: str, record_id: int) -> dict:
    rows = run(f"SELECT * FROM {table} WHERE id = %s", (record_id,))
    if not rows:
        raise HTTPException(status_code=404, detail=f"Record {record_id} not found")
    return rows[0]

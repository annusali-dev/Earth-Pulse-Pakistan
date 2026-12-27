from fastapi import APIRouter, Query

from app.api.dependencies import Common, get_one, list_page

router = APIRouter(prefix="/api/earthquakes", tags=["earthquakes"])


@router.get("")
def list_earthquakes(common: Common, min_magnitude: float | None = Query(None, ge=0, le=10)):
    return list_page("earthquake_events", "occurred_at", common, [("magnitude >= %s", min_magnitude)])


@router.get("/{record_id}")
def get_earthquake(record_id: int):
    return get_one("earthquake_events", record_id)

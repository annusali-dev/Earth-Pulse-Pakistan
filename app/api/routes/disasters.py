from typing import Literal

from fastapi import APIRouter

from app.api.dependencies import Common, get_one, list_page

router = APIRouter(prefix="/api/disasters", tags=["disasters"])


@router.get("")
def list_disasters(common: Common, category: Literal["flood", "earthquake", "wildfire"] | None = None,
                   alert_level: str | None = None):
    return list_page("disaster_events", "start_time", common,
                     [("disaster_type = %s", category), ("lower(alert_level) = lower(%s)", alert_level)])


@router.get("/{record_id}")
def get_disaster(record_id: int):
    return get_one("disaster_events", record_id)

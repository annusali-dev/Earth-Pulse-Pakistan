from fastapi import APIRouter

from app.api.dependencies import Common, get_one, list_page

router = APIRouter(prefix="/api/fires", tags=["fires"])


@router.get("")
def list_fires(common: Common):
    return list_page("fire_events", "acquisition_time", common)


@router.get("/{record_id}")
def get_fire(record_id: int):
    return get_one("fire_events", record_id)

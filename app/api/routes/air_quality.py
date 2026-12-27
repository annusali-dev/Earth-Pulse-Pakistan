from fastapi import APIRouter, HTTPException

from app.api.dependencies import Common, list_page
from app.config.locations import CITIES

router = APIRouter(prefix="/api/air-quality", tags=["air-quality"])


def _check_city(city: str | None) -> str | None:
    if city is not None and city.title() not in CITIES:
        raise HTTPException(status_code=404, detail=f"Unsupported city. Use one of: {', '.join(CITIES)}")
    return city.title() if city else None


@router.get("")
def list_records(common: Common, city: str | None = None):
    return list_page("air_quality_observations", "observed_at", common, [("city = %s", _check_city(city))])


@router.get("/{city}")
def list_for_city(city: str, common: Common):
    return list_page("air_quality_observations", "observed_at", common, [("city = %s", _check_city(city))])

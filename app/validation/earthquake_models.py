from datetime import datetime

from pydantic import Field

from app.validation.base import Lat, Lon, Record


class EarthquakeRecord(Record):
    source_id: str
    magnitude: float | None = Field(default=None, ge=-2, le=10)
    magnitude_type: str | None = None
    depth_km: float | None = Field(default=None, ge=-5, le=800)
    latitude: Lat
    longitude: Lon
    location: str | None = None
    occurred_at: datetime
    event_url: str | None = None

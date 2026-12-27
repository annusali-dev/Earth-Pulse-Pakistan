from datetime import datetime

from pydantic import Field

from app.validation.base import Lat, Lon, Record


class FireRecord(Record):
    source_id: str | None = None
    latitude: Lat
    longitude: Lon
    brightness: float | None = Field(default=None, ge=0)
    confidence: str | None = None
    frp: float | None = Field(default=None, ge=0)
    satellite: str | None = None
    instrument: str | None = None
    acquisition_time: datetime
    daynight: str | None = None

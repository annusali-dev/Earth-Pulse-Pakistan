from datetime import datetime
from typing import Literal

from app.validation.base import Lat, Lon, Record


class DisasterRecord(Record):
    source_id: str
    disaster_type: Literal["flood", "earthquake", "wildfire"]
    event_name: str | None = None
    alert_level: str | None = None
    country: str | None = None
    latitude: Lat | None = None
    longitude: Lon | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    description: str | None = None
    source_url: str | None = None

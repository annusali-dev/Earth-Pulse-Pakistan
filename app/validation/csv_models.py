from datetime import datetime
from typing import Literal

from pydantic import field_validator

from app.validation.base import Lat, Lon, Record


class CsvRecord(Record):
    """One row of the CSV inbox. Schema is documented in csv_ingestion.py."""
    category: Literal["fire", "earthquake", "disaster", "weather", "air_quality"]
    timestamp: datetime
    latitude: Lat
    longitude: Lon
    record_id: str | None = None
    city: str | None = None
    location: str | None = None
    magnitude: float | None = None
    depth: float | None = None
    depth_unit: str | None = None
    brightness: float | None = None
    confidence: str | None = None
    frp: float | None = None
    disaster_type: str | None = None
    event_name: str | None = None
    alert_level: str | None = None
    description: str | None = None
    temperature: float | None = None
    temperature_unit: str | None = None
    humidity: float | None = None
    pressure: float | None = None
    wind_speed: float | None = None
    wind_speed_unit: str | None = None
    pm25: float | None = None
    pm10: float | None = None
    aqi: int | None = None

    @field_validator("category", mode="before")
    @classmethod
    def lower_category(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

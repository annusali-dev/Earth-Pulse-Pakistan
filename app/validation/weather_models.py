from datetime import datetime

from pydantic import Field, field_validator

from app.config.locations import CITIES
from app.validation.base import Lat, Lon, Record


class WeatherRecord(Record):
    city: str
    latitude: Lat | None = None
    longitude: Lon | None = None
    temperature_c: float | None = Field(default=None, ge=-90, le=60)
    feels_like_c: float | None = Field(default=None, ge=-90, le=70)
    humidity: float | None = Field(default=None, ge=0, le=100)
    pressure: float | None = Field(default=None, ge=300, le=1100)
    wind_speed_ms: float | None = Field(default=None, ge=0, le=120)
    wind_direction: float | None = Field(default=None, ge=0, le=360)
    weather_description: str | None = None
    cloud_coverage: float | None = Field(default=None, ge=0, le=100)
    observed_at: datetime

    @field_validator("city")
    @classmethod
    def supported_city(cls, value: str) -> str:
        if value.title() not in CITIES:
            raise ValueError(f"unsupported city {value!r}")
        return value.title()

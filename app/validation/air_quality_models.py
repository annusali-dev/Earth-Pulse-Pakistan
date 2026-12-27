from datetime import datetime

from pydantic import Field, field_validator

from app.validation.base import Lat, Lon, Record
from app.config.locations import CITIES


class AirQualityRecord(Record):
    city: str
    latitude: Lat | None = None
    longitude: Lon | None = None
    aqi: int | None = Field(default=None, ge=1, le=5)  # OpenWeather scale: 1 good .. 5 very poor
    pm25: float | None = Field(default=None, ge=0)
    pm10: float | None = Field(default=None, ge=0)
    co: float | None = Field(default=None, ge=0)
    no2: float | None = Field(default=None, ge=0)
    so2: float | None = Field(default=None, ge=0)
    o3: float | None = Field(default=None, ge=0)
    observed_at: datetime


    @field_validator("city")
    @classmethod
    def supported_city(cls, value: str) -> str:
        if value.title() not in CITIES:
            raise ValueError(f"unsupported city {value!r}")
        return value.title()

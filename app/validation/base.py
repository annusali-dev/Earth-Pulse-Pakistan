"""Shared base for all Pydantic models: strips text, turns empty-looking values into None,
and converts every datetime to UTC."""
from datetime import datetime, timezone
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Lat = Annotated[float, Field(ge=-90, le=90)]
Lon = Annotated[float, Field(ge=-180, le=180)]
EMPTY = {"", "nan", "null", "none", "n/a", "na"}


class Record(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def empty_to_none(cls, data):
        if isinstance(data, dict):
            return {k: (None if isinstance(v, str) and v.strip().lower() in EMPTY else v)
                    for k, v in data.items()}
        return data

    @field_validator("*")
    @classmethod
    def to_utc(cls, value):
        if isinstance(value, datetime):
            if value.tzinfo is None:
                return value.replace(tzinfo=timezone.utc)  # no timezone given: assume UTC
            return value.astimezone(timezone.utc)
        return value

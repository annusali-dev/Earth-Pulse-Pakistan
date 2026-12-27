"""USGS earthquakes (GeoJSON, no API key) inside the Pakistan bounding box."""
from datetime import datetime, timedelta, timezone

from app.config.locations import PAKISTAN_BBOX as B
from app.config.settings import settings
from app.ingestion.http_client import get
from app.ingestion.raw_staging import Collected

URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"


def collect(state: dict) -> list[Collected]:
    start = datetime.now(timezone.utc) - timedelta(days=settings.usgs_lookback_days)
    params = {"format": "geojson", "starttime": start.strftime("%Y-%m-%dT%H:%M:%S"),
              "minlatitude": B["south"], "maxlatitude": B["north"],
              "minlongitude": B["west"], "maxlongitude": B["east"], "orderby": "time"}
    data = get("USGS", URL, params).json()
    return [Collected("usgs", len(data.get("features", [])), payload=data, request=params)]

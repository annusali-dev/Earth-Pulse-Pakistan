"""OpenWeatherMap current weather + air pollution for the five cities (one batch)."""
import logging
import time

from app.config.locations import CITIES
from app.config.settings import settings
from app.ingestion.http_client import get
from app.ingestion.raw_staging import Collected

log = logging.getLogger(__name__)
BASE = "https://api.openweathermap.org/data/2.5"


def collect(state: dict) -> list[Collected]:
    cities: dict = {}
    errors: dict = {}
    for city, (lat, lon) in CITIES.items():
        params = {"lat": lat, "lon": lon, "appid": settings.openweathermap_api_key}
        try:
            weather = get(f"OpenWeather weather {city}", f"{BASE}/weather", {**params, "units": "metric"}).json()
            air = get(f"OpenWeather air {city}", f"{BASE}/air_pollution", params).json()
            cities[city] = {"weather": weather, "air_pollution": air}
        except RuntimeError as exc:
            log.error("%s", exc)
            errors[city] = str(exc)
        time.sleep(0.5)  # be gentle with the rate limit
    if not cities:
        raise RuntimeError("OpenWeather: every city failed")
    payload = {"cities": cities, "errors": errors}
    return [Collected("openweather", len(cities), payload=payload,
                      request={"cities": list(CITIES), "units": "metric"})]

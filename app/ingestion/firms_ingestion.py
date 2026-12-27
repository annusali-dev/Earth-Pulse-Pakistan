"""NASA FIRMS: satellite fire hotspots, returned as CSV text."""
from app.config.locations import PAKISTAN_BBOX as B
from app.config.settings import settings
from app.ingestion.http_client import get
from app.ingestion.raw_staging import Collected

URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{product}/{area}/{days}"


def collect(state: dict) -> list[Collected]:
    area = f"{B['west']},{B['south']},{B['east']},{B['north']}"
    url = URL.format(key=settings.firms_api_key, product=settings.firms_source,
                     area=area, days=settings.firms_day_range)
    text = get("FIRMS", url).text
    # FIRMS answers HTTP 200 with a plain-text message when the key is wrong.
    if not text.lstrip().lower().startswith("latitude"):
        raise RuntimeError("FIRMS: unexpected response (check FIRMS_API_KEY)")
    count = max(len(text.strip().splitlines()) - 1, 0)
    request = {"url": url.replace(settings.firms_api_key, "***")}
    return [Collected("firms", count, payload_text=text, request=request)]

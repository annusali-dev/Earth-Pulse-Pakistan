"""GDACS: floods, earthquakes and wildfires worldwide (no key). Filtering to Pakistan
happens when records are processed, so the raw file keeps the whole response."""
from datetime import datetime, timedelta, timezone

from app.config.settings import settings
from app.ingestion.http_client import get
from app.ingestion.raw_staging import Collected

URL = "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"


def collect(state: dict) -> list[Collected]:
    today = datetime.now(timezone.utc)
    params = {"eventlist": "EQ;FL;WF",
              "fromdate": (today - timedelta(days=settings.gdacs_lookback_days)).strftime("%Y-%m-%d"),
              "todate": today.strftime("%Y-%m-%d")}
    response = get("GDACS", URL, params)
    data = response.json() if response.text.strip() else {"features": []}
    return [Collected("gdacs", len(data.get("features", [])), payload=data, request=params)]

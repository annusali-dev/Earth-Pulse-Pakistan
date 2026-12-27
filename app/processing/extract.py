"""Turns a staged raw file into plain row dicts, one per record, tagged with a kind.
This is the only place that knows each API's response layout."""
import csv
import io
from datetime import datetime, timezone
from typing import Any, Iterator


def dig(data: Any, *keys: Any) -> Any:
    """Safe nested lookup: returns None instead of raising when a field is missing."""
    for key in keys:
        try:
            data = data[key]
        except (KeyError, IndexError, TypeError):
            return None
    return data


def _epoch_iso(seconds: Any) -> str | None:
    return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat() if isinstance(seconds, (int, float)) else None


def _firms(wrapper: dict) -> Iterator[tuple[str, dict]]:
    for row in csv.DictReader(io.StringIO(wrapper["payload_text"])):
        time_text = (row.get("acq_time") or "").strip().zfill(4)
        date = (row.get("acq_date") or "").strip()
        yield "fire", {
            "latitude": row.get("latitude"), "longitude": row.get("longitude"),
            "brightness": row.get("bright_ti4") or row.get("brightness"),
            "confidence": row.get("confidence"), "frp": row.get("frp"),
            "satellite": row.get("satellite"), "instrument": row.get("instrument"),
            "daynight": row.get("daynight"),
            "acquisition_time": f"{date}T{time_text[:2]}:{time_text[2:]}:00" if date else None}


def _usgs(wrapper: dict) -> Iterator[tuple[str, dict]]:
    for feature in wrapper["payload"].get("features", []):
        props = feature.get("properties") or {}
        coords = dig(feature, "geometry", "coordinates") or [None, None, None]
        yield "earthquake", {
            "source_id": feature.get("id"), "magnitude": props.get("mag"),
            "magnitude_type": props.get("magType"), "depth_km": dig(coords, 2),
            "latitude": dig(coords, 1), "longitude": dig(coords, 0), "location": props.get("place"),
            "occurred_at": _epoch_iso((props.get("time") or 0) / 1000) if props.get("time") else None,
            "event_url": props.get("url")}


GDACS_TYPES = {"EQ": "earthquake", "FL": "flood", "WF": "wildfire"}


def _is_pakistan(props: dict) -> bool:
    if "pakistan" in str(props.get("country") or "").lower():
        return True
    for item in props.get("affectedcountries") or []:
        if isinstance(item, dict) and "pakistan" in str(item.get("countryname", "")).lower():
            return True
    return False


def _gdacs(wrapper: dict) -> Iterator[tuple[str, dict]]:
    for feature in wrapper["payload"].get("features", []):
        props = feature.get("properties") or {}
        if not _is_pakistan(props):
            continue  # worldwide feed: keep only Pakistan events
        coords = dig(feature, "geometry", "coordinates") or [None, None]
        kind = props.get("eventtype")
        yield "disaster", {
            "source_id": f"{kind}{props.get('eventid')}", "disaster_type": GDACS_TYPES.get(kind),
            "event_name": props.get("eventname") or props.get("name"),
            "alert_level": props.get("alertlevel"), "country": props.get("country"),
            "latitude": dig(coords, 1), "longitude": dig(coords, 0),
            "start_time": props.get("fromdate"), "end_time": props.get("todate"),
            "description": props.get("description"), "source_url": dig(props, "url", "report")}


def _openweather(wrapper: dict) -> Iterator[tuple[str, dict]]:
    for city, data in wrapper["payload"]["cities"].items():
        w, air = data.get("weather") or {}, dig(data, "air_pollution", "list", 0) or {}
        yield "weather", {
            "city": city, "latitude": dig(w, "coord", "lat"), "longitude": dig(w, "coord", "lon"),
            "temperature_c": dig(w, "main", "temp"), "feels_like_c": dig(w, "main", "feels_like"),
            "humidity": dig(w, "main", "humidity"), "pressure": dig(w, "main", "pressure"),
            "wind_speed_ms": dig(w, "wind", "speed"), "wind_direction": dig(w, "wind", "deg"),
            "weather_description": dig(w, "weather", 0, "description"),
            "cloud_coverage": dig(w, "clouds", "all"), "observed_at": _epoch_iso(w.get("dt"))}
        comp = air.get("components") or {}
        yield "air_quality", {
            "city": city, "latitude": dig(data, "air_pollution", "coord", "lat"),
            "longitude": dig(data, "air_pollution", "coord", "lon"),
            "aqi": dig(air, "main", "aqi"), "pm25": comp.get("pm2_5"), "pm10": comp.get("pm10"),
            "co": comp.get("co"), "no2": comp.get("no2"), "so2": comp.get("so2"), "o3": comp.get("o3"),
            "observed_at": _epoch_iso(air.get("dt"))}


def _csv(wrapper: dict) -> Iterator[tuple[str, dict]]:
    reader = csv.DictReader(io.StringIO(wrapper["payload_text"]))
    reader.fieldnames = [h.strip().lower() for h in reader.fieldnames or []]
    for row in reader:
        if None in row:
            yield "malformed", {"error": "row has more columns than the header"}
        else:
            yield "csv", row


EXTRACTORS = {"firms": _firms, "usgs": _usgs, "gdacs": _gdacs, "openweather": _openweather, "csv": _csv}


def extract_records(wrapper: dict) -> list[tuple[str, dict]]:
    extractor = EXTRACTORS.get(wrapper.get("source"))
    if extractor is None:
        raise ValueError(f"unknown source {wrapper.get('source')!r}")
    return list(extractor(wrapper))

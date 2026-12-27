"""Gives every record the same internal shape:
{category, source, source_id, event_time, data}. CSV rows are mapped here too."""
from app.processing.deduplicator import fingerprint
from app.processing.derived_metrics import aqi_level
from app.processing.unit_converter import to_celsius, to_km, to_ms
from app.validation.csv_models import CsvRecord

EVENT_TIME = {"fire": "acquisition_time", "earthquake": "occurred_at", "disaster": "start_time",
              "weather": "observed_at", "air_quality": "observed_at"}


def csv_to_category(row: CsvRecord) -> tuple[str, dict]:
    """Maps a CSV row to the fields of its category, converting units on the way."""
    cat = row.category
    when = row.timestamp.isoformat()
    ident = f"csv:{row.record_id}" if row.record_id else "csv:" + fingerprint(
        cat, when, row.latitude, row.longitude, row.city, row.magnitude, row.temperature,
        row.pm25, row.event_name)
    if cat == "fire":
        return cat, {"source_id": ident, "latitude": row.latitude, "longitude": row.longitude,
                     "brightness": row.brightness, "confidence": row.confidence, "frp": row.frp,
                     "acquisition_time": when}
    if cat == "earthquake":
        depth = to_km(row.depth, row.depth_unit or "km") if row.depth is not None else None
        return cat, {"source_id": ident, "magnitude": row.magnitude, "depth_km": depth,
                     "latitude": row.latitude, "longitude": row.longitude,
                     "location": row.location, "occurred_at": when}
    if cat == "disaster":
        return cat, {"source_id": ident, "disaster_type": row.disaster_type,
                     "event_name": row.event_name, "alert_level": row.alert_level,
                     "latitude": row.latitude, "longitude": row.longitude,
                     "start_time": when, "description": row.description}
    if cat == "weather":
        temp = to_celsius(row.temperature, row.temperature_unit or "c") if row.temperature is not None else None
        wind = to_ms(row.wind_speed, row.wind_speed_unit or "ms") if row.wind_speed is not None else None
        return cat, {"city": row.city, "latitude": row.latitude, "longitude": row.longitude,
                     "temperature_c": temp, "humidity": row.humidity, "pressure": row.pressure,
                     "wind_speed_ms": wind, "observed_at": when}
    return cat, {"city": row.city, "latitude": row.latitude, "longitude": row.longitude,
                 "aqi": row.aqi, "pm25": row.pm25, "pm10": row.pm10, "observed_at": when}


def normalize(category: str, source: str, data: dict) -> dict:
    data = dict(data)
    if category == "fire":
        data["source_id"] = data.get("source_id") or (
            f"{data['latitude']:.5f}|{data['longitude']:.5f}|{data['acquisition_time']}|{data.get('satellite')}")
        source_id = data["source_id"]
    elif category in ("earthquake", "disaster"):
        source_id = data["source_id"]
    else:  # weather and air quality: identity is city + observation time
        source_id = f"{data['city']}|{data['observed_at']}"
    if category == "air_quality":
        data["aqi_level"] = aqi_level(data.get("aqi"))
    return {"category": category, "source": source, "source_id": source_id,
            "event_time": data.get(EVENT_TIME[category]), "data": data}

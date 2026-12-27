from fastapi import APIRouter

from app.api.dependencies import run
from app.config.locations import CITIES

router = APIRouter(prefix="/api", tags=["summary"])
TABLES = {"fires": "fire_events", "earthquakes": "earthquake_events", "disasters": "disaster_events",
          "weather": "weather_observations", "air_quality": "air_quality_observations"}


@router.get("/summary")
def summary():
    counts = {name: run(f"SELECT count(*) AS n FROM {table}")[0]["n"] for name, table in TABLES.items()}
    latest = run("SELECT max(t) AS latest FROM (" + " UNION ALL ".join(
        f"SELECT max(created_at) AS t FROM {table}" for table in TABLES.values()) + ") x")[0]["latest"]
    quake = run("SELECT round(avg(magnitude)::numeric, 2) AS avg_magnitude, max(magnitude) AS max_magnitude "
                "FROM earthquake_events")[0]
    weather = run("SELECT DISTINCT ON (city) * FROM weather_observations ORDER BY city, observed_at DESC")
    air = run("SELECT DISTINCT ON (city) * FROM air_quality_observations ORDER BY city, observed_at DESC")
    return {"counts": counts, "latest_update": latest, "earthquakes": quake,
            "latest_weather": weather, "latest_air_quality": air,
            "averages": {"temperature_c": _avg(weather, "temperature_c"), "pm25": _avg(air, "pm25"),
                         "pm10": _avg(air, "pm10")}}


def _avg(rows: list[dict], field: str):
    values = [r[field] for r in rows if r[field] is not None]
    return round(sum(values) / len(values), 2) if values else None


@router.get("/cities")
def cities():
    return [{"city": name, "latitude": lat, "longitude": lon} for name, (lat, lon) in CITIES.items()]

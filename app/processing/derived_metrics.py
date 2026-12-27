"""Simple descriptive numbers only: no prediction, no machine learning."""
AQI_LEVELS = {1: "Good", 2: "Fair", 3: "Moderate", 4: "Poor", 5: "Very Poor"}  # OpenWeather scale


def aqi_level(aqi: int | None) -> str | None:
    return AQI_LEVELS.get(aqi)


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def summarize(records: list[dict]) -> dict:
    def numbers(category: str, field: str) -> list[float]:
        return [r["data"][field] for r in records
                if r["category"] == category and r["data"].get(field) is not None]

    counts: dict[str, int] = {}
    for record in records:
        counts[record["category"]] = counts.get(record["category"], 0) + 1
    return {"counts": counts,
            "avg_magnitude": _avg(numbers("earthquake", "magnitude")),
            "avg_temperature_c": _avg(numbers("weather", "temperature_c")),
            "avg_pm25": _avg(numbers("air_quality", "pm25")),
            "avg_pm10": _avg(numbers("air_quality", "pm10"))}

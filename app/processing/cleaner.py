"""Cleaning after validation: tidy whitespace and use one consistent text casing."""
CASING = {"city": str.title, "alert_level": str.title, "disaster_type": str.lower,
          "confidence": str.lower, "daynight": str.upper, "weather_description": str.lower}


def clean(data: dict) -> dict:
    out = {}
    for key, value in data.items():
        if isinstance(value, str):
            value = " ".join(value.split()) or None
            if value is not None and key in CASING:
                value = CASING[key](value)
        out[key] = value
    return out

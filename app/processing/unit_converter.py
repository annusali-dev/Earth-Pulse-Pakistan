"""Converts to the normalized units: Celsius, m/s and km. Unknown units raise an error,
because we never convert blindly."""


def _lookup(value: float, unit: str, factors: dict, name: str) -> float:
    key = unit.strip().lower()
    if key not in factors:
        raise ValueError(f"unknown {name} unit {unit!r}")
    return factors[key](value)


def to_celsius(value: float, unit: str = "c") -> float:
    table = {"c": lambda v: v, "celsius": lambda v: v,
             "f": lambda v: (v - 32) * 5 / 9, "fahrenheit": lambda v: (v - 32) * 5 / 9,
             "k": lambda v: v - 273.15, "kelvin": lambda v: v - 273.15}
    return _lookup(value, unit, table, "temperature")


def to_ms(value: float, unit: str = "ms") -> float:
    ms = lambda v: v  # noqa: E731
    kmh = lambda v: v / 3.6  # noqa: E731
    table = {"ms": ms, "m/s": ms, "kmh": kmh, "km/h": kmh, "kph": kmh,
             "mph": lambda v: v * 0.44704, "knots": lambda v: v * 0.514444}
    return _lookup(value, unit, table, "wind speed")


def to_km(value: float, unit: str = "km") -> float:
    table = {"km": lambda v: v, "m": lambda v: v / 1000, "mi": lambda v: v * 1.609344}
    return _lookup(value, unit, table, "distance")

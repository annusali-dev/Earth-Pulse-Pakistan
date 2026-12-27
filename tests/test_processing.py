"""Offline tests with SYNTHETIC records shaped like the documented API formats.
They prove our code, not the real APIs. Run: python -m tests.test_processing"""
import json
from pathlib import Path

from app.processing.pipeline import process_wrapper
from app.processing.unit_converter import to_celsius, to_km, to_ms


def wrap(source, payload=None, text=None):
    return {"source": source, "payload": payload, "payload_text": text}


def test_units():
    assert round(to_celsius(68, "f"), 1) == 20.0
    assert round(to_ms(18, "kmh"), 1) == 5.0
    assert to_km(12000, "m") == 12
    try:
        to_ms(5, "furlongs")
        raise AssertionError("unknown unit must fail")
    except ValueError:
        pass


def test_csv_sample():
    text = Path("samples/sample_inbox.csv").read_text()
    result = process_wrapper(wrap("csv", text=text))
    assert len(result.records) == 3, result.rejected
    assert len(result.rejected) == 1  # unsupported city "Atlantis"
    weather = next(r for r in result.records if r["category"] == "weather")
    assert weather["data"]["temperature_c"] == 20.0
    quake = next(r for r in result.records if r["category"] == "earthquake")
    assert quake["data"]["depth_km"] == 12.0 and quake["source_id"] == "csv:test-eq-1"
    air = next(r for r in result.records if r["category"] == "air_quality")
    assert air["data"]["aqi_level"] == "Poor"


def test_usgs_and_duplicates():
    feature = {"id": "test1", "properties": {"mag": 5.1, "magType": "mb", "place": "  Test   place ",
               "time": 1766476800000, "url": "http://x"}, "geometry": {"coordinates": [71.0, 35.0, 10.0]}}
    bad = {"id": "test2", "properties": {"mag": 99, "time": 1766476800000}, "geometry": {"coordinates": [71, 35, 5]}}
    result = process_wrapper(wrap("usgs", {"features": [feature, feature, bad]}))
    assert len(result.records) == 1 and result.duplicates == 1 and len(result.rejected) == 1
    assert result.records[0]["data"]["location"] == "Test place"


def test_firms():
    text = ("latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,instrument,confidence,"
            "version,bright_ti5,frp,daynight\n31.1,72.2,330.5,0.4,0.4,2026-12-23,537,N,VIIRS,n,2.0NRT,290,4.2,N\n"
            "99,72.2,330.5,0.4,0.4,2026-12-23,537,N,VIIRS,n,2.0NRT,290,4.2,N\n")
    result = process_wrapper(wrap("firms", text=text))
    assert len(result.records) == 1 and len(result.rejected) == 1
    assert result.records[0]["data"]["acquisition_time"].startswith("2026-12-23T05:37")


def test_gdacs_filters_pakistan():
    def feat(country, eid):
        return {"properties": {"eventtype": "FL", "eventid": eid, "eventname": "Test", "alertlevel": "orange",
                "country": country, "fromdate": "2026-12-20T00:00:00", "todate": "2026-12-22T00:00:00"},
                "geometry": {"coordinates": [70.1, 28.4]}}
    result = process_wrapper(wrap("gdacs", {"features": [feat("Pakistan", 1), feat("Peru", 2)]}))
    assert len(result.records) == 1 and result.records[0]["data"]["alert_level"] == "Orange"


def test_openweather():
    city = {"weather": {"coord": {"lat": 31.5, "lon": 74.3}, "main": {"temp": 18.2, "feels_like": 17.5,
            "humidity": 60, "pressure": 1015}, "wind": {"speed": 3.1, "deg": 200}, "clouds": {"all": 20},
            "weather": [{"description": "Haze"}], "dt": 1766476800},
            "air_pollution": {"coord": {"lat": 31.5, "lon": 74.3}, "list": [{"dt": 1766476800,
            "main": {"aqi": 5}, "components": {"pm2_5": 150.2, "pm10": 210.0, "co": 900.0}}]}}
    result = process_wrapper(wrap("openweather", {"cities": {"Lahore": city}}))
    assert len(result.records) == 2 and result.summary["avg_pm25"] == 150.2


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)

"""validate -> clean -> normalize/convert -> deduplicate -> derived metrics, for one batch."""
import logging
from dataclasses import dataclass, field

from pydantic import ValidationError

from app.processing.cleaner import clean
from app.processing.deduplicator import deduplicate
from app.processing.derived_metrics import summarize
from app.processing.extract import extract_records
from app.processing.normalizer import csv_to_category, normalize
from app.validation.air_quality_models import AirQualityRecord
from app.validation.csv_models import CsvRecord
from app.validation.disaster_models import DisasterRecord
from app.validation.earthquake_models import EarthquakeRecord
from app.validation.fire_models import FireRecord
from app.validation.weather_models import WeatherRecord

log = logging.getLogger(__name__)
MODELS = {"fire": FireRecord, "earthquake": EarthquakeRecord, "disaster": DisasterRecord,
          "weather": WeatherRecord, "air_quality": AirQualityRecord, "csv": CsvRecord}


@dataclass
class PipelineResult:
    records: list[dict] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)
    duplicates: int = 0
    summary: dict = field(default_factory=dict)


def process_one(kind: str, row: dict, source: str) -> dict:
    if kind == "malformed":
        raise ValueError(row["error"])
    model = MODELS[kind].model_validate(row)
    category = kind
    if kind == "csv":
        category, mapped = csv_to_category(model)
        model = MODELS[category].model_validate(mapped)  # validate the converted values again
    return normalize(category, source, clean(model.model_dump(mode="json")))


def process_wrapper(wrapper: dict) -> PipelineResult:
    """A bad record is rejected and counted; it never stops the batch."""
    source = wrapper["source"]
    result = PipelineResult()
    accepted: list[dict] = []
    for kind, row in extract_records(wrapper):
        try:
            accepted.append(process_one(kind, row, source))
        except (ValidationError, ValueError, TypeError) as exc:
            result.rejected.append({"kind": kind, "error": str(exc).replace("\n", " ")[:300]})
    result.records, result.duplicates = deduplicate(accepted)
    result.summary = summarize(result.records)
    log.info("Batch %s: %d valid, %d rejected, %d duplicates", source, len(result.records),
             len(result.rejected), result.duplicates)
    return result

import logging

from prometheus_client import push_to_gateway

from app.config.settings import settings
from app.monitoring.metrics import IngestionMetrics

log = logging.getLogger(__name__)


def push(metrics: IngestionMetrics, source: str) -> None:
    """One group per source, so the number of series stays small. Failure is not fatal."""
    try:
        push_to_gateway(settings.pushgateway_url, job="ingestor", registry=metrics.registry,
                        grouping_key={"source": source})
    except Exception as exc:
        log.warning("Pushgateway push failed (%s)", type(exc).__name__)

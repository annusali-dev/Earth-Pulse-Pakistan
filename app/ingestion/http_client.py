"""GET with retries. Error messages never contain the URL, because URLs hold API keys."""
import logging
import time

import httpx

log = logging.getLogger(__name__)
RETRY_STATUS = {429, 500, 502, 503, 504}


def get(name: str, url: str, params: dict | None = None, tries: int = 3) -> httpx.Response:
    last_error = "unknown error"
    for attempt in range(1, tries + 1):
        try:
            response = httpx.get(url, params=params, timeout=30, follow_redirects=True)
            if response.status_code in RETRY_STATUS:
                last_error = f"HTTP {response.status_code}"
            elif response.status_code >= 400:
                raise RuntimeError(f"{name}: HTTP {response.status_code}")
            else:
                return response
        except httpx.HTTPError as exc:
            last_error = type(exc).__name__
        log.warning("%s request failed (%s), attempt %d/%d", name, last_error, attempt, tries)
        if attempt < tries:
            time.sleep(2 ** attempt)
    raise RuntimeError(f"{name}: failed after {tries} attempts ({last_error})")

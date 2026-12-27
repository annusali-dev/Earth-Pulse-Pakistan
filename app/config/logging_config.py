"""One logging format for every service."""
import logging
import os


def setup_logging() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
    # httpx prints full URLs (they contain API keys) and pika is very chatty
    for noisy in ("httpx", "httpcore", "pika"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

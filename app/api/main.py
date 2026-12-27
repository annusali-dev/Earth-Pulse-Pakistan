import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api import websocket
from app.api.routes import air_quality, disasters, earthquakes, fires, health, summary, weather
from app.config.logging_config import setup_logging
from app.database.connection import get_connection
from app.monitoring import metrics

setup_logging()
log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(websocket.redis_listener())
    yield
    task.cancel()


app = FastAPI(title="EarthPulse Pakistan", lifespan=lifespan)
for module in (health, fires, earthquakes, disasters, weather, air_quality, summary):
    app.include_router(module.router)
app.include_router(websocket.router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    level = logging.DEBUG if request.url.path == "/metrics" else logging.INFO
    log.log(level, "%s %s -> %d (%.0f ms)", request.method, request.url.path, response.status_code,
            (time.monotonic() - start) * 1000)
    return response


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics():
    try:  # refresh the database_up gauge at every scrape
        with get_connection() as conn:
            conn.execute("SELECT 1")
        metrics.DATABASE_UP.set(1)
    except Exception:
        metrics.DATABASE_UP.set(0)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

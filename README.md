# EarthPulse Pakistan - Natural Events and Environmental Monitoring Pipeline

## 1. Summary and objective
A pipeline that **collects** natural-hazard, weather and air-quality data for Pakistan, **stores the raw data**, **queues** it in RabbitMQ, **cleans** it with 3 workers, **stores** it in PostgreSQL, and **streams** updates live to a dashboard. It shows distributed processing, fault tolerance, safe storage and real-time communication.

## 2. Architecture and data flow
```
4 APIs + CSV inbox -> ingestor (cron) -> raw files (staging) -> RabbitMQ -> 3 workers
   -> validate -> clean -> normalize/convert units -> deduplicate -> derived metrics
   -> PostgreSQL (upsert, COMMIT) -> Redis Pub/Sub -> FastAPI -> REST + WebSocket -> dashboard
Monitoring: workers/API (/metrics) + ingestor (Pushgateway) + RabbitMQ -> Prometheus -> Grafana
```
Redis publishes **only after** the database commit. Failed batches are never dropped.

## 3. Data sources
| Source | What | Key |
|---|---|---|
| NASA FIRMS | satellite fire hotspots (CSV, Pakistan bounding box) | `FIRMS_API_KEY` |
| USGS | earthquakes (GeoJSON, bounding box) | none |
| GDACS | floods, earthquakes, wildfires worldwide; we keep Pakistan events | none |
| OpenWeatherMap | weather + air quality for Lahore, Multan, Islamabad, Karachi, Peshawar | `OPENWEATHERMAP_API_KEY` |
| CSV inbox | `data/csv_inbox/*.csv` | - |

**CSV schema** (see `app/ingestion/csv_ingestion.py`): required `category, timestamp, latitude, longitude`; optional `record_id, city, location, magnitude, depth, depth_unit, brightness, confidence, frp, disaster_type, event_name, alert_level, description, temperature, temperature_unit, humidity, pressure, wind_speed, wind_speed_unit, pm25, pm10, aqi`. Categories: fire, earthquake, disaster, weather, air_quality. Times are ISO 8601 (UTC if no zone). Files are never deleted; the same file (SHA-256) is imported once; bad rows are rejected and logged. Try `samples/sample_inbox.csv` (one row is deliberately bad).

## 4. Technology stack
Python, Pydantic, RabbitMQ, PostgreSQL, Redis Pub/Sub, FastAPI (REST + WebSockets), nginx (static dashboard), Prometheus, Pushgateway, Grafana, Docker Compose.

## 5. Folder structure
`app/ingestion` (cron job, raw staging) - `app/messaging` (RabbitMQ topology, publishers, Redis) - `app/workers` (worker, retry/DLQ, store) - `app/validation` (Pydantic models) - `app/processing` (cleaning, units, dedup, metrics) - `app/database` - `app/api` (FastAPI) - `app/dashboard` (HTML/CSS/JS) - `monitoring` (Prometheus, Grafana) - `database/init.sql` - `tests` - `samples`.

## 6. Database schema
`batches` (batch_id, source, file_path, status pending/processing/done/failed), `fire_events`, `earthquake_events`, `disaster_events`, `weather_observations`, `air_quality_observations`, `ingestion_logs`, `processing_logs`. Created automatically from `database/init.sql` on the first start.

## 7. RabbitMQ design
Topic exchange `earthpulse.exchange`; routing keys `earthpulse.source.firms|usgs|gdacs|openweather|csv`; queue `earthpulse.processing.queue` (quorum, delivery limit 10); `earthpulse.retry.queue` (10 s delay, then back to the main queue); dead-letter exchange `earthpulse.dlx` and queue `earthpulse.dlq`. Created by the `init-rabbit` service. **One message per batch**: `batch_id, source, category, raw_path, collected_at, record_count, attempt`.

## 8. Workers
Identical processes (default 3), prefetch 1, each takes one batch at a time. A message is **acknowledged only after** processing and the database commit succeed. A worker crash leaves the message unacknowledged, so RabbitMQ gives it to another worker.

## 9. Validation, cleaning, units, deduplication, metrics
- **Pydantic** checks required fields, types, ranges, lat/lon, dates (to UTC), supported cities and categories. A bad record is rejected and counted; the batch continues.
- **Cleaning:** whitespace and consistent casing. **Normalization:** one internal shape. **Units:** Celsius, m/s, km (unknown units raise an error; units are only converted when known).
- **Deduplication:** FIRMS = position+time+satellite; USGS = event id; GDACS = type+event id; weather/air = city+observation time; CSV = `record_id` or a fingerprint.
- **Derived metrics:** counts, average magnitude/temperature/PM2.5/PM10, `aqi_level` (Good, Fair, Moderate, Poor, Very Poor on OpenWeather's 1-5 index). No prediction.

## 10. PostgreSQL upserts
`INSERT ... ON CONFLICT` with unique keys: fire and USGS/GDACS by `source_id`; weather and air quality by `(city, observed_at)`. Rules: fire, weather, air quality = **keep** the existing row; earthquakes and disasters = **update** if values changed (latest wins). One transaction per batch. Replaying a batch never creates duplicates.

## 11. Redis Pub/Sub
Channels `earthpulse.fires|earthquakes|disasters|weather|air_quality|system`. Each message has category, source, record id, data, event time, update type. If Redis is down the batch still succeeds (PostgreSQL is the source of truth) and the error is counted.

## 12. REST endpoints (port 8000; interactive docs at `/docs`)
`/`, `/health`, `/health/services`, `/api/fires[/id]`, `/api/earthquakes[/id]`, `/api/disasters[/id]`, `/api/weather[/city]`, `/api/air-quality[/city]`, `/api/summary`, `/api/cities`, `/api/system`, `/metrics`. Query parameters: `limit, offset, start_date, end_date, city, min_magnitude, category, alert_level`.

## 13. WebSocket and dashboard
`/ws/live` sends JSON `{channel, event}`. The dashboard (http://localhost:8080) loads data over REST, opens the WebSocket, updates sections when messages arrive, and reconnects (reloading from REST) after a drop. Sections: overview, air quality (with alerts), weather, live activity, system status, disasters, earthquakes, fires.

## 14. Retries and the Dead Letter Queue
**Exactly 3 total attempts.** Attempt 1 fails -> retry queue (10 s) -> attempt 2 fails -> retry queue (10 s) -> attempt 3 fails -> `earthpulse.dlq` with the original message, error, time and attempts. The attempt number travels inside the message and a header. A worker crash does **not** use up an attempt (RabbitMQ redelivers the unacknowledged message). A **database outage** also does not use an attempt: the worker waits and keeps the message unacknowledged.

## 15. Monitoring
Workers and the API expose `/metrics` (scraped by Prometheus every 15 s; workers are found through Docker DNS). The ingestor is short-lived, so it **pushes** its metrics to the Pushgateway (counters there show the latest run, not running totals). RabbitMQ's own plugin provides queue depth. Grafana (http://localhost:3000, user `admin`, your `GRAFANA_PASSWORD`) loads the **EarthPulse Pipeline Health** dashboard and the **QueueBacklog** alert (queue above 20 for 2 minutes) from files at startup.

## 16. Docker Compose services and ports
ingestor, worker (x3), postgres, rabbitmq (UI 15672), redis, init-rabbit (one-shot), api (8000), aqi-ui/nginx (8080), prometheus (9090), pushgateway, grafana (3000), check (optional test). Volumes: postgres, rabbitmq, raw data, prometheus, grafana; `data/csv_inbox` is a normal folder.

## 17. Setup and run (Windows PowerShell, inside the project folder)
```
copy .env.example .env
notepad .env          # set 3 passwords and the 2 API keys
docker compose up -d --build
docker compose run --rm check
```
Stop: `docker compose down` (data kept). Full reset: `docker compose down -v` (**deletes all data**).

## 18. Tests
```
docker compose run --rm --no-deps check python -m tests.test_processing
docker compose run --rm check python -m tests.test_database
```
These use clearly labelled synthetic or TEST records. Real API behaviour is only verified by the ingestor logs.

## 19. Demo sequence
1. `docker compose up -d --build`, open Grafana, RabbitMQ and the dashboard.
2. Watch `docker compose logs -f ingestor worker`: raw files appear in `raw/...`, batches flow, rows are stored.
3. Copy `samples/sample_inbox.csv` into `data/csv_inbox` and run `docker compose exec ingestor python -m app.ingestion.run`.
4. REST: `curl.exe http://localhost:8000/api/summary`.
5. **Scaling:** set `PROCESSING_DELAY_SECONDS=2` in `.env`, `docker compose up -d`, then run `docker compose up -d --scale worker=1`, queue 50 batches with `docker compose run --rm --no-deps ingestor python -m app.tools.batch_tools burst 50`, note the time in Grafana; repeat with `--scale worker=4`.
6. **Worker crash:** while batches run, run `docker ps`, then `docker kill <one worker container name>`; its batch returns to the queue and another worker finishes it.
7. **Database outage:** `docker compose stop postgres`, run the ingestor, watch workers wait, then `docker compose start postgres`: they catch up.
8. **Replay:** find a batch id in the worker logs, then `docker compose run --rm --no-deps ingestor python -m app.tools.batch_tools replay <id>`; the row counts in `/api/summary` do not change.
9. **Retries and DLQ:** `... batch_tools bad`; in 30 s the DLQ shows 1 message in RabbitMQ.
10. **Alert:** with 1 worker and a 2 s delay, queue 50 batches; QueueBacklog fires in Grafana after 2 minutes.

## 20. Troubleshooting
- `docker` not found / engine will not start: install Docker Desktop, run `wsl --update`, restart.
- OpenWeather `401`: a new key can take up to 2 hours to activate.
- FIRMS returns 0 rows: there may be no fires in the window; try `FIRMS_DAY_RANGE=5`.
- Changed `init.sql` or queue settings: `docker compose down -v`.
- Port already in use: change `API_PORT`, `UI_PORT` or `GRAFANA_PORT` in `.env`.
- Never paste unredacted logs or `.env` publicly.

## 21. Known limitations
FIRMS and USGS use a rectangle around Pakistan, so some neighbouring-country records appear. Pushgateway counters show the latest run only. The dashboard shows the 15 newest rows per table.

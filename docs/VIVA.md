# Viva preparation (answers match the actual code)

## Python
- **Where is configuration read?** `app/config/settings.py` uses pydantic-settings; values come from `.env`. Missing passwords stop Compose with a clear message.
- **How do you avoid leaking API keys?** `http_client.py` re-raises errors without URLs, raw files store a redacted URL, and `logging_config.py` silences the httpx logger.
- **How are errors handled?** Each source in `run.py` is wrapped in try/except, so one failing API does not stop the others. Bad records are rejected one by one.
- **How is CSV processed?** `csv_ingestion.py` checks headers and hashes the file; the worker parses rows with `csv.DictReader` and validates each one.

## Data engineering
- **Why keep raw data?** Replay after a failure, auditing, and fixing bugs without re-calling the APIs. `raw_staging.py` never overwrites (mode `"x"`).
- **Why one message per batch?** Fewer messages, simple replay, and the `batches` table tracks each file.
- **Normalization / deduplication?** One internal shape; source-aware identity keys. The database unique keys finish the job across batches.
- **Why is the ingestor separate from the workers?** Collecting and transforming are different jobs; collection can continue while processing is slow or down.

## Distributed systems
- **Exchange / routing key / queue?** The exchange routes by routing key (`earthpulse.source.usgs`) into the queue the workers share.
- **What is an acknowledgement?** The worker tells RabbitMQ the work is done. We ack only after the database commit, so a crash means redelivery, not loss.
- **Retries?** 3 total attempts via the retry queue (10 s TTL), then the DLQ. Attempt count is stored in the message.
- **Worker crash?** The unacknowledged message returns to the queue; a delivery limit of 10 stops a batch that keeps crashing workers.
- **Idempotency?** Processing a batch twice gives the same rows because of `ON CONFLICT` on unique keys.

## Database
- **Primary vs unique key?** `id` identifies a row; `source_id` or `(city, observed_at)` identify the real-world record. Upserts use the unique key.
- **Upsert rules?** Fire/weather/air: keep. Earthquake/disaster: update only if a value changed.
- **SQL injection?** All values are parameters; only constant table and column names are in SQL text.

## Real-time
- **Why Redis?** Workers and the API are separate processes; Pub/Sub carries events between them instantly. It is not storage; PostgreSQL is.
- **REST vs WebSocket?** REST: the client asks. WebSocket: one open connection, the server pushes. The dashboard uses REST for initial data and after reconnects, WebSocket for live updates.
- **Redis is down?** Batches still succeed; the API subscriber reconnects every 3 s.

## Monitoring
- **Counter vs gauge?** A counter only goes up (batches processed); a gauge goes up and down (queue depth, workers up).
- **Why Pushgateway?** The ingestor exits after each run, so Prometheus cannot scrape it.
- **Why monitor workers and failures?** To see throughput, backlog, retries and DLQ before users notice; QueueBacklog alerts when work piles up.

## Deployment
- **Container / volume / service name?** A container is an isolated process; a volume keeps data after it stops; containers reach each other by service name (`postgres`, `rabbitmq`), not localhost.
- **How do you scale workers?** `docker compose up -d --scale worker=4`.

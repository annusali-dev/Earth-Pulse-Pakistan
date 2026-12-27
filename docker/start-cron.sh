#!/bin/sh
# Cron jobs do not inherit container variables, so save them for cron first.
set -e
printenv > /etc/environment
echo "${INGEST_CRON} root cd /app && /usr/local/bin/python -m app.ingestion.run > /proc/1/fd/1 2>&1" > /etc/cron.d/ingest
chmod 0644 /etc/cron.d/ingest
# Run once at startup so the demo does not wait for the first cron tick
python -m app.ingestion.run || true
exec cron -f

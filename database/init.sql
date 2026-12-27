CREATE TABLE batches (
    batch_id UUID PRIMARY KEY, source TEXT NOT NULL, file_path TEXT NOT NULL,
    file_hash TEXT, status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','processing','done','failed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now());

CREATE TABLE fire_events (
    id BIGSERIAL PRIMARY KEY, source_id TEXT NOT NULL UNIQUE,
    latitude DOUBLE PRECISION NOT NULL, longitude DOUBLE PRECISION NOT NULL,
    brightness DOUBLE PRECISION, confidence TEXT, frp DOUBLE PRECISION,
    satellite TEXT, instrument TEXT, acquisition_time TIMESTAMPTZ NOT NULL, daynight TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now());

CREATE TABLE earthquake_events (
    id BIGSERIAL PRIMARY KEY, source_id TEXT NOT NULL UNIQUE,
    magnitude DOUBLE PRECISION, magnitude_type TEXT, depth_km DOUBLE PRECISION,
    latitude DOUBLE PRECISION NOT NULL, longitude DOUBLE PRECISION NOT NULL,
    location TEXT, occurred_at TIMESTAMPTZ NOT NULL, event_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now());

CREATE TABLE disaster_events (
    id BIGSERIAL PRIMARY KEY, source_id TEXT NOT NULL UNIQUE,
    disaster_type TEXT NOT NULL, event_name TEXT, alert_level TEXT, country TEXT,
    latitude DOUBLE PRECISION, longitude DOUBLE PRECISION,
    start_time TIMESTAMPTZ, end_time TIMESTAMPTZ, description TEXT, source_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now());

CREATE TABLE weather_observations (
    id BIGSERIAL PRIMARY KEY, city TEXT NOT NULL,
    latitude DOUBLE PRECISION, longitude DOUBLE PRECISION,
    temperature_c DOUBLE PRECISION, feels_like_c DOUBLE PRECISION, humidity DOUBLE PRECISION,
    pressure DOUBLE PRECISION, wind_speed_ms DOUBLE PRECISION, wind_direction DOUBLE PRECISION,
    weather_description TEXT, cloud_coverage DOUBLE PRECISION,
    observed_at TIMESTAMPTZ NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (city, observed_at));

CREATE TABLE air_quality_observations (
    id BIGSERIAL PRIMARY KEY, city TEXT NOT NULL,
    latitude DOUBLE PRECISION, longitude DOUBLE PRECISION,
    aqi INTEGER, aqi_level TEXT, pm25 DOUBLE PRECISION, pm10 DOUBLE PRECISION,
    co DOUBLE PRECISION, no2 DOUBLE PRECISION, so2 DOUBLE PRECISION, o3 DOUBLE PRECISION,
    observed_at TIMESTAMPTZ NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (city, observed_at));

CREATE TABLE ingestion_logs (
    id BIGSERIAL PRIMARY KEY, source TEXT NOT NULL, started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ, records_collected INTEGER DEFAULT 0,
    status TEXT NOT NULL, error_message TEXT);

CREATE TABLE processing_logs (
    id BIGSERIAL PRIMARY KEY, source TEXT, record_identifier TEXT, worker_identifier TEXT,
    attempt_count INTEGER NOT NULL, status TEXT NOT NULL, error_message TEXT,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now());

CREATE INDEX ON fire_events (acquisition_time);
CREATE INDEX ON earthquake_events (occurred_at);
CREATE INDEX ON disaster_events (start_time);
CREATE INDEX ON batches (status);

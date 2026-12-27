"""All configuration, read from environment variables (.env)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    firms_api_key: str = ""
    openweathermap_api_key: str = ""

    postgres_db: str
    postgres_user: str
    postgres_password: str
    postgres_host: str = "postgres"
    postgres_port: int = 5432

    rabbitmq_user: str
    rabbitmq_password: str
    rabbitmq_host: str = "rabbitmq"
    rabbitmq_port: int = 5672

    redis_host: str = "redis"
    redis_port: int = 6379

    data_dir: str = "data"
    firms_source: str = "VIIRS_SNPP_NRT"
    firms_day_range: int = 2
    usgs_lookback_days: int = 7
    gdacs_lookback_days: int = 7
    firms_interval_minutes: int = 180
    usgs_interval_minutes: int = 10
    gdacs_interval_minutes: int = 30
    openweather_interval_minutes: int = 10
    processing_delay_seconds: float = 0

    max_attempts: int = 3
    retry_delay_seconds: int = 10
    pushgateway_url: str = "pushgateway:9091"

    def require_api_keys(self) -> None:
        """Called by the ingestor only; other services need no API keys."""
        missing = [name.upper() for name in ("firms_api_key", "openweathermap_api_key")
                   if not getattr(self, name)]
        if missing:
            raise SystemExit(f"Missing in .env: {', '.join(missing)}")


settings = Settings()

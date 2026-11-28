from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables (or backend/.env)."""

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent.parent / ".env",
        extra="ignore",
    )

    # --- Runtime ---
    ENVIRONMENT: str = "development"  # development | test | production

    # --- Database ---
    DATABASE_URL: str
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    # Create missing tables on start-up (handy for a fresh RDS instance / local dev).
    AUTO_CREATE_TABLES: bool = False

    # --- Auth ---
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRES_HOURS: int = 744

    # --- HTTP ---
    # Comma-separated list of allowed origins, or "*" for any.
    CORS_ORIGINS: str = "*"

    # --- Background jobs ---
    # Only ONE instance in a scaled-out deployment should run the forecast
    # scheduler, otherwise every web server would run the same job.
    SCHEDULER_ENABLED: bool = True
    # How often (minutes) the scheduler re-reads restaurant schedules from the
    # database, so changes made through any API instance are picked up.
    SCHEDULER_SYNC_MINUTES: int = 5

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()

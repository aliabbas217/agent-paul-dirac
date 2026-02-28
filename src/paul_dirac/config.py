from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # PostgreSQL
    database_url: str = "postgresql://postgres:postgres@localhost:5432/paul_dirac"

    # Google Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # arXiv search
    search_window_days: int = 3
    max_results_per_topic: int = 50

    # Relevance filtering
    relevance_threshold: float = 0.6

    # Scheduler — cron expression: "minute hour day month day_of_week"
    cron_schedule: str = "0 8 * * *"

    # Logging
    log_level: str = "INFO"

    @property
    def cron_parts(self) -> dict[str, str]:
        """Parse cron_schedule into APScheduler CronTrigger kwargs."""
        parts = self.cron_schedule.split()
        fields = ["minute", "hour", "day", "month", "day_of_week"]
        return dict(zip(fields, parts))


settings = Settings()

"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """AdPulse application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./adpulse.db"
    ingest_interval_seconds: int = 300
    mock_ads_base_url: str = "http://localhost:8000/mock-ads"
    demo_api_key_acme: str = "adpulse_acme_demo_key_2026"
    demo_api_key_nova: str = "adpulse_nova_demo_key_2026"
    webhook_timeout_seconds: int = 5
    cors_origins: str = "http://localhost:4200,http://localhost:8080"
    enable_scheduler: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

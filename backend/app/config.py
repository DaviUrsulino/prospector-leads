from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://prospector:prospector@db:5432/prospector"
    google_places_api_key: str | None = None
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:3001"]
    enrichment_timeout_seconds: float = 5.0
    enrichment_concurrency: int = 5
    evolution_api_url: str = "http://vivavoz_evolution:8080"
    evolution_api_key: str | None = None
    evolution_instance: str = "vivavoz"
    webhook_url: str | None = None  # ex: http://vivavoz_backend:8000/webhook/whatsapp

    class Config:
        env_file = ".env"


settings = Settings()

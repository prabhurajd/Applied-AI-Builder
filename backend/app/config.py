from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    google_api_key: str = ""
    openrouter_api_key: str = ""

    primary_model_provider: str = "gemini"
    gemini_model: str = "gemini-2.0-flash-exp"
    openrouter_model: str = "anthropic/claude-3.5-sonnet"

    storage_dir: str = "./storage"
    cors_origins: str = "http://localhost:3000"

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir).resolve()
        (p / "jobs").mkdir(parents=True, exist_ok=True)
        (p / "outputs").mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()

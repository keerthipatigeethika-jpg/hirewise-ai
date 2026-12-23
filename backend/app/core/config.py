"""Application configuration loaded from environment variables (.env)."""

from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve project directories cleanly regardless of where uvicorn is launched from.
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_DB_PATH = BACKEND_DIR / "hirewise.db"
DEFAULT_UPLOAD_DIR = BACKEND_DIR / "uploads"
SAMPLE_DATA_DIR = PROJECT_ROOT / "sample-data"


class Settings(BaseSettings):
    """Central settings for HireWise AI.

    Values are read from environment variables or a `.env` file.
    Keeping secrets here ensures API keys are NEVER exposed to the frontend.
    """

    app_name: str = "HireWise AI API"
    app_version: str = "0.2.0"

    # AI settings (used starting in Phase 4)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    demo_mode: bool = False

    # Database & file storage
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    upload_dir: str = str(DEFAULT_UPLOAD_DIR)
    max_upload_size_mb: int = 10

    # Frontend origin allowed to call this API (CORS)
    frontend_url: str = "http://localhost:5173"

    # Auth secret (used in Phase 9)
    jwt_secret_key: str = "change_me_to_a_long_random_secret_in_phase_9"

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def has_real_gemini_key(self) -> bool:
        """Return True only when a non-placeholder Gemini API key is configured."""
        key = self.gemini_api_key.strip()
        if not key:
            return False
        lower = key.lower()
        return "your_gemini_api_key" not in lower and "placeholder" not in lower

    @property
    def is_demo_mode(self) -> bool:
        """Run in clearly labeled Demo Mode if forced or if no API key is present."""
        return self.demo_mode or not self.has_real_gemini_key

    @property
    def cors_origins(self) -> list[str]:
        """Allow configured frontend URL(s) (comma-separated) plus local Vite dev ports."""
        configured = [
            origin.strip().rstrip("/")
            for origin in self.frontend_url.split(",")
            if origin.strip()
        ]
        origins = [
            *configured,
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ]
        # Remove duplicates while preserving order.
        return list(dict.fromkeys(origins))


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so .env is only read once."""
    return Settings()

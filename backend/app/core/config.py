"""Application settings, loaded from environment variables (prefix ``OPENHEALTH_``) or a ``.env`` file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OPENHEALTH_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "OpenHealth"
    version: str = "2.0.0"
    environment: str = Field(default="development", description="development | staging | production")

    # HTTP
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    max_upload_mb: int = 200
    max_frames: int = Field(default=300, description="Longer videos are sampled evenly down to this many frames")

    # Logging
    log_level: str = "INFO"
    log_json: bool = False
    log_dir: Path | None = BACKEND_ROOT / "logs"

    # Models
    registry_dir: Path = BACKEND_ROOT.parent / "Artifacts" / "registry"

    # Results and uploaded frames. Anything older than the retention period is deleted at start-up.
    data_dir: Path = BACKEND_ROOT / "data"
    retention_days: int = 30

    # Async job queue
    queue_workers: int = 2
    queue_max_size: int = 100
    job_timeout_seconds: float = 120.0

    # LLM insights (Gemini). Without an API key the curated knowledge base is used.
    gemini_api_key: str | None = Field(default=None, validation_alias="GEMINI_API_KEY")
    gemini_model: str = "gemini-2.5-flash"
    llm_timeout_seconds: float = 45.0

    # Chat. Nemotron runs at NVIDIA and needs a key. Without one, a model in Ollama on this computer answers.
    # Without either, questions are answered with the matching MedlinePlus page.
    nvidia_api_key: str | None = Field(default=None, validation_alias="NVIDIA_API_KEY")
    nvidia_url: str = "https://integrate.api.nvidia.com/v1/"
    nvidia_model: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    ollama_url: str | None = "http://localhost:11434/v1/"
    ollama_model: str = "gemma3:4b"
    ollama_timeout_seconds: float = 180.0
    # Lets the chat search the web, with any model. The search words go to Ollama.
    web_search_key: str | None = Field(default=None, description="Key from https://ollama.com/settings/keys")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()

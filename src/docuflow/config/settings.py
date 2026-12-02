from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_name: str = "qwen3.5:9b"
    model_base_url: str = "http://localhost:11434"

    database_url: str = "postgresql://kaneki@localhost:5432/docuflow"
    postgres_pool_min_size: int = Field(default=1, ge=1)
    postgres_pool_max_size: int = Field(default=10, ge=1)
    max_upload_size_mb: int = Field(default=20, gt=0)

    ocr_review_confidence_threshold: float = Field(
        default=0.90,
        ge=0,
        le=1,
    )
    max_pdf_pages: int = Field(default=200, gt=0)
    max_pdf_page_dimension_points: float = Field(default=14_400, gt=0)
    max_pdf_rendered_pixels: int = Field(default=100_000_000, gt=0)
    ollama_connect_timeout_seconds: float = Field(default=5, gt=0)
    ollama_read_timeout_seconds: float = Field(default=120, gt=0)
    ollama_max_retries: int = Field(default=2, ge=0, le=5)
    ollama_retry_backoff_seconds: float = Field(default=0.25, ge=0, le=5)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

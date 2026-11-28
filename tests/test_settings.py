import pytest
from pydantic import ValidationError

from docuflow.config.settings import Settings


@pytest.mark.parametrize(
    "override",
    [
        {"ocr_review_confidence_threshold": 1.01},
        {"max_pdf_pages": 0},
        {"max_pdf_page_dimension_points": 0},
        {"max_pdf_rendered_pixels": 0},
        {"ollama_connect_timeout_seconds": 0},
        {"ollama_read_timeout_seconds": 0},
        {"ollama_max_retries": 6},
        {"ollama_retry_backoff_seconds": -0.1},
    ],
)
def test_settings_reject_invalid_resource_and_retry_values(override):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **override)


def test_settings_load_environment_overrides(monkeypatch):
    monkeypatch.setenv("MODEL_NAME", "test-model")
    monkeypatch.setenv("OCR_REVIEW_CONFIDENCE_THRESHOLD", "0.85")
    monkeypatch.setenv("MAX_PDF_PAGES", "25")
    monkeypatch.setenv("OLLAMA_MAX_RETRIES", "1")

    settings = Settings(_env_file=None)

    assert settings.model_name == "test-model"
    assert settings.ocr_review_confidence_threshold == 0.85
    assert settings.max_pdf_pages == 25
    assert settings.ollama_max_retries == 1

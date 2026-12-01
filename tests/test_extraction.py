from json import JSONDecodeError
from unittest.mock import MagicMock, patch

import httpx
import pytest
from langchain_core.exceptions import OutputParserException
from ollama import ResponseError
from pydantic import ValidationError

from docuflow.agents.errors import (
    ExtractionErrorCode,
    InvoiceExtractionError,
)
from docuflow.agents.extraction_agent import (
    extract_invoice,
    extract_invoice_with_context,
)
from docuflow.config.settings import settings
from docuflow.models.invoice import Invoice
from docuflow.tools.ollama_client import llm

EXTRACTION_CASES = [
    (extract_invoice, InvoiceExtractionError, "Invoice text"),
]


def test_extract_invoice_remains_backward_compatible():
    expected_invoice = Invoice(
        invoice_number="INV-2026-001",
        currency="MAD",
        total="1200.00",
    )

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_invoice.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_invoice("Invoice text")

    assert isinstance(result, Invoice)
    assert result.invoice_number == "INV-2026-001"
    assert result.total == 1200


def test_extract_invoice_with_context_preserves_explicit_net_amount():
    expected_invoice = Invoice(
        line_items=[
            {
                "description": "Widget",
                "net_amount": "10.00",
                "gross_amount": "12.00",
            }
        ]
    )
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_invoice.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_invoice_with_context("Description Net Amount\nWidget 10.00")

    assert result.has_explicit_net_column is True
    assert result.has_explicit_gross_column is False
    assert result.invoice.line_items[0].net_amount == 10
    assert result.invoice.line_items[0].gross_amount is None


def test_extract_invoice_with_context_preserves_explicit_gross_amount():
    expected_invoice = Invoice(
        line_items=[
            {
                "description": "Widget",
                "net_amount": "10.00",
                "gross_amount": "12.00",
            }
        ]
    )
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_invoice.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_invoice_with_context("Description Gross Amount\nWidget 12.00")

    assert result.has_explicit_net_column is False
    assert result.has_explicit_gross_column is True
    assert result.invoice.line_items[0].net_amount is None
    assert result.invoice.line_items[0].gross_amount == 12


def test_extract_invoice_with_context_clears_amounts_for_generic_amount_column():
    expected_invoice = Invoice(
        line_items=[
            {
                "description": "Widget",
                "net_amount": "10.00",
                "gross_amount": "12.00",
            }
        ]
    )
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_invoice.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_invoice_with_context("Description Amount\nWidget 10.00")

    assert result.has_explicit_net_column is False
    assert result.has_explicit_gross_column is False
    assert result.invoice.line_items[0].net_amount is None
    assert result.invoice.line_items[0].gross_amount is None


def test_extract_invoice_rejects_empty_text():
    with pytest.raises(InvoiceExtractionError) as exc_info:
        extract_invoice("")

    assert exc_info.value.code == ExtractionErrorCode.EMPTY_DOCUMENT_TEXT


def test_extract_invoice_rejects_whitespace_text():
    with pytest.raises(InvoiceExtractionError) as exc_info:
        extract_invoice("   \n  ")

    assert exc_info.value.code == ExtractionErrorCode.EMPTY_DOCUMENT_TEXT


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_rejects_missing_text(
    extractor,
    error_type,
    document_text,
):
    with pytest.raises(error_type) as exc_info:
        extractor(None)

    assert exc_info.value.code == ExtractionErrorCode.EMPTY_DOCUMENT_TEXT


def test_extract_invoice_raises_when_llm_fails():
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = RuntimeError("LLM connection failed")

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(InvoiceExtractionError) as exc_info:
            extract_invoice("Invoice text")

    assert exc_info.value.code == ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR
    assert exc_info.value.__cause__ is mock_chain.invoke.side_effect


def test_extract_invoice_does_not_call_llm_with_empty_text():
    with (
        patch("docuflow.agents.extraction_agent.llm") as mock_llm,
        pytest.raises(InvoiceExtractionError),
    ):
        extract_invoice("")

    mock_llm.with_structured_output.assert_not_called()


def test_extract_invoice_uses_required_schema():
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = {}

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        extract_invoice("Invoice text")

    schema = mock_llm.with_structured_output.call_args.args[0]

    assert schema["required"] == list(schema["properties"].keys())


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_none_structured_output(
    extractor,
    error_type,
    document_text,
):
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = None

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.INVALID_STRUCTURED_OUTPUT


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_ollama_connection_failure(
    extractor,
    error_type,
    document_text,
):
    failure = httpx.ConnectError("Connection refused")
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = failure

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.OLLAMA_CONNECTION_FAILED
    assert exc_info.value.__cause__ is failure
    assert "Connection refused" in exc_info.value.message


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_ollama_connection_timeout(
    extractor,
    error_type,
    document_text,
):
    failure = httpx.ConnectTimeout("Ollama connection timed out")
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = failure

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.OLLAMA_CONNECTION_FAILED
    assert exc_info.value.__cause__ is failure


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_model_call_failure(
    extractor,
    error_type,
    document_text,
):
    failure = ResponseError("model not found", status_code=404)
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = failure

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.LLM_MODEL_CALL_FAILED
    assert exc_info.value.__cause__ is failure
    assert "model not found" in exc_info.value.message


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_malformed_structured_output(
    extractor,
    error_type,
    document_text,
):
    failure = OutputParserException("Could not parse model output as JSON")
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = failure

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.INVALID_STRUCTURED_OUTPUT
    assert exc_info.value.__cause__ is failure
    assert "Could not parse model output as JSON" in exc_info.value.message


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_json_decode_failure(
    extractor,
    error_type,
    document_text,
):
    failure = JSONDecodeError("Invalid JSON", "{", 0)
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = failure

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.INVALID_STRUCTURED_OUTPUT
    assert exc_info.value.__cause__ is failure


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_non_object_structured_output(
    extractor,
    error_type,
    document_text,
):
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = ["not", "an", "object"]

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.INVALID_STRUCTURED_OUTPUT
    assert "expected an object" in exc_info.value.message
    assert exc_info.value.__cause__ is None


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_pydantic_validation_failure(
    extractor,
    error_type,
    document_text,
):
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = {"total": "not-a-decimal"}

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.SCHEMA_VALIDATION_FAILED
    assert isinstance(exc_info.value.__cause__, ValidationError)
    assert "total" in exc_info.value.message


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_unexpected_internal_error(
    extractor,
    error_type,
    document_text,
):
    failure = RuntimeError("unexpected setup bug")

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.side_effect = failure

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR
    assert exc_info.value.__cause__ is failure
    assert "unexpected setup bug" in exc_info.value.message


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_model_timeout(
    extractor,
    error_type,
    document_text,
):
    failure = httpx.ReadTimeout("model call timed out")
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = failure

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.LLM_MODEL_CALL_FAILED
    assert exc_info.value.__cause__ is failure


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_classifies_model_transport_failure(
    extractor,
    error_type,
    document_text,
):
    failure = httpx.ReadError("connection dropped during model call")
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = failure

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert exc_info.value.code == ExtractionErrorCode.LLM_MODEL_CALL_FAILED
    assert exc_info.value.__cause__ is failure


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_succeeds_without_retry_on_first_attempt(
    extractor,
    error_type,
    document_text,
):
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = {}

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        extractor(document_text)

    mock_chain.invoke.assert_called_once()


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_retries_transient_failure_then_succeeds(
    extractor,
    error_type,
    document_text,
    monkeypatch,
):
    failure = httpx.ConnectTimeout("Ollama connection timed out")
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = [failure, {}]
    monkeypatch.setattr(settings, "ollama_max_retries", 1)
    monkeypatch.setattr(settings, "ollama_retry_backoff_seconds", 0)

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        extractor(document_text)

    assert mock_chain.invoke.call_count == 2


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_preserves_last_error_after_retry_limit(
    extractor,
    error_type,
    document_text,
    monkeypatch,
):
    failure = httpx.ConnectTimeout("Ollama connection timed out")
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = [failure, failure]
    monkeypatch.setattr(settings, "ollama_max_retries", 1)
    monkeypatch.setattr(settings, "ollama_retry_backoff_seconds", 0)

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert mock_chain.invoke.call_count == 2
    assert exc_info.value.code == ExtractionErrorCode.OLLAMA_CONNECTION_FAILED
    assert exc_info.value.__cause__ is failure


@pytest.mark.parametrize(
    ("extractor", "error_type", "document_text"),
    EXTRACTION_CASES,
)
def test_extraction_does_not_retry_permanent_model_error(
    extractor,
    error_type,
    document_text,
    monkeypatch,
):
    failure = ResponseError("model not found", status_code=404)
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = failure
    monkeypatch.setattr(settings, "ollama_max_retries", 3)

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(error_type) as exc_info:
            extractor(document_text)

    assert mock_chain.invoke.call_count == 1
    assert exc_info.value.code == ExtractionErrorCode.LLM_MODEL_CALL_FAILED
    assert exc_info.value.__cause__ is failure


def test_ollama_client_uses_configured_connect_and_read_timeouts():
    timeout = llm.client_kwargs["timeout"]

    assert isinstance(timeout, httpx.Timeout)
    assert timeout.connect == settings.ollama_connect_timeout_seconds
    assert timeout.read == settings.ollama_read_timeout_seconds
    assert timeout.write == settings.ollama_read_timeout_seconds

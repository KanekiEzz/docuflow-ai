
from unittest.mock import MagicMock, patch

import pytest

from docuflow.agents.errors import (ExtractionErrorCode, InvoiceExtractionError)
from docuflow.agents.extraction_agent import extract_invoice
from docuflow.models.invoice import Invoice


def test_extract_invoice_returns_invoice():
    expected_invoice = Invoice(
        invoice_number="INV-2026-001",
        currency="MAD",
        total="1200.00",
    )

    mock_chain = MagicMock()
    # mock_chain.invoke.return_value = expected_invoice
    mock_chain.invoke.return_value = expected_invoice.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        result = extract_invoice("Invoice text")

    assert isinstance(result, Invoice)
    assert result.invoice_number == "INV-2026-001"
    assert result.total == 1200


def test_extract_invoice_rejects_empty_text():
    with pytest.raises(InvoiceExtractionError) as exc_info:
        extract_invoice("")

    assert exc_info.value.code == ExtractionErrorCode.EMPTY_DOCUMENT_TEXT


def test_extract_invoice_rejects_whitespace_text():
    with pytest.raises(InvoiceExtractionError) as exc_info:
        extract_invoice("   \n  ")

    assert exc_info.value.code == ExtractionErrorCode.EMPTY_DOCUMENT_TEXT


def test_extract_invoice_raises_when_llm_fails():
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = RuntimeError("LLM connection failed")

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(InvoiceExtractionError) as exc_info:
            extract_invoice("Invoice text")

    assert exc_info.value.code == ExtractionErrorCode.LLM_EXTRACTION_FAILED


def test_extract_invoice_does_not_call_llm_with_empty_text():
    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        with pytest.raises(InvoiceExtractionError):
            extract_invoice("")

    mock_llm.with_structured_output.assert_not_called()
    
    
# def test_extract_invoice_uses_required_schema():
#     mock_chain = MagicMock()
#     mock_chain.invoke.return_value = {}

#     with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
#         mock_llm.with_structured_output.return_value = mock_chain

#         with pytest.raises(InvoiceExtractionError):
#             extract_invoice("Invoice text")

#     schema = mock_llm.with_structured_output.call_args.args[0]

#     assert schema["required"] == list(schema["properties"].keys())

def test_extract_invoice_uses_required_schema():
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = {}

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        extract_invoice("Invoice text")

    schema = mock_llm.with_structured_output.call_args.args[0]

    assert schema["required"] == list(schema["properties"].keys())
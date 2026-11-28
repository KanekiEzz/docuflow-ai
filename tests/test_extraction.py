from datetime import date
from decimal import Decimal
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
    PurchaseOrderExtractionError,
)
from docuflow.agents.extraction_agent import (
    extract_invoice,
    extract_purchase_order,
)
from docuflow.config.settings import settings
from docuflow.ingestion.normalizer import extract_explicit_single_line_total
from docuflow.models.invoice import Invoice
from docuflow.models.purchase_order import PurchaseOrder
from docuflow.tools.ollama_client import llm

EXTRACTION_CASES = [
    (extract_invoice, InvoiceExtractionError, "Invoice text"),
    (extract_purchase_order, PurchaseOrderExtractionError, "Purchase order text"),
]


def test_extract_invoice_returns_invoice():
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


def test_extract_purchase_order_returns_purchase_order():
    expected_po = PurchaseOrder(
        po_number="PO-2026-001",
        po_date=date(2026, 8, 1),
        delivery_date=date(2026, 8, 8),
        supplier={"name": "Fictional Gulf Foods LLC"},
        buyer={"name": "Example Grocery Trading LLC"},
        line_items=[
            {
                "sku": "SUP-WAT-330",
                "description": "Sparkling Water 330ml",
                "quantity": Decimal(24),
                "unit_price": Decimal("2.50"),
                "tax_rate": Decimal(5),
                "net_amount": None,
            }
        ],
        subtotal=Decimal("60.00"),
        tax_amount=Decimal("3.00"),
        total=Decimal("63.00"),
        currency="AED",
    )

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_po.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_purchase_order("Purchase order text")

    assert isinstance(result, PurchaseOrder)
    assert result.po_number == "PO-2026-001"
    assert result.supplier.name == "Fictional Gulf Foods LLC"
    assert result.buyer.name == "Example Grocery Trading LLC"
    assert result.line_items[0].sku == "SUP-WAT-330"
    assert result.total == Decimal("63.00")
    assert result.line_items[0].net_amount is None


def test_extract_purchase_order_rejects_empty_text():
    with pytest.raises(PurchaseOrderExtractionError) as exc_info:
        extract_purchase_order("")

    assert exc_info.value.code == ExtractionErrorCode.EMPTY_DOCUMENT_TEXT


def test_extract_purchase_order_rejects_whitespace_text():
    with pytest.raises(PurchaseOrderExtractionError) as exc_info:
        extract_purchase_order("   \n  ")

    assert exc_info.value.code == ExtractionErrorCode.EMPTY_DOCUMENT_TEXT


def test_extract_purchase_order_does_not_call_llm_with_empty_text():
    with (
        patch("docuflow.agents.extraction_agent.llm") as mock_llm,
        pytest.raises(PurchaseOrderExtractionError),
    ):
        extract_purchase_order("")

    mock_llm.with_structured_output.assert_not_called()


def test_extract_purchase_order_raises_when_llm_fails():
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = RuntimeError("LLM connection failed")

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(PurchaseOrderExtractionError) as exc_info:
            extract_purchase_order("Purchase order text")

    assert exc_info.value.code == ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR
    assert exc_info.value.__cause__ is mock_chain.invoke.side_effect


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


def test_extract_purchase_order_uses_required_schema():
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = {}

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        extract_purchase_order("Purchase order text")

    schema = mock_llm.with_structured_output.call_args.args[0]

    assert schema["required"] == list(schema["properties"].keys())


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


def test_extract_purchase_order_overrides_incorrect_llm_dates():
    expected_po = PurchaseOrder(
        po_number="PO-2026-001",
        po_date=date(2020, 1, 1),
        delivery_date=date(2020, 1, 2),
    )

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_po.model_dump()

    source_text = """
    PO Date: 01 Aug 2026
    Requested delivery date
    08 Aug 2026
    """

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_purchase_order(source_text)

    assert result.po_date == date(2026, 8, 1)
    assert result.delivery_date == date(2026, 8, 8)


def test_extract_labeled_date_returns_none_when_label_missing():
    from docuflow.agents.extraction_agent import _extract_labeled_date

    text = "PO Number: PO-2026-001"

    assert _extract_labeled_date(text, "PO Date") is None


def test_extract_labeled_date_returns_none_for_invalid_date():
    from docuflow.agents.extraction_agent import _extract_labeled_date

    text = "PO Date: 32 Aug 2026"

    assert _extract_labeled_date(text, "PO Date") is None


@pytest.mark.parametrize(
    ("raw_date", "expected_date"),
    [
        ("27-Nov-2026", date(2026, 11, 27)),
        ("November 27, 2026", date(2026, 11, 27)),
        ("Nov 27 2026", date(2026, 11, 27)),
    ],
)
def test_extract_labeled_date_supports_unambiguous_common_formats(
    raw_date,
    expected_date,
):
    from docuflow.agents.extraction_agent import _extract_labeled_date

    assert _extract_labeled_date(f"PO Date: {raw_date}", "PO Date") == expected_date


def test_extract_explicit_single_line_total_preserves_negative_grouped_amount():
    text = """
    LINE TOTAL (USD)
    -1,234.56
    Subtotal
    -1,234.56
    """

    assert extract_explicit_single_line_total(text) == Decimal("-1234.56")


def test_extract_purchase_order_maps_explicit_line_total():
    expected_po = PurchaseOrder(
        po_number="PO-2026-001",
        line_items=[
            {
                "sku": "SUP-WAT-330",
                "description": "Sparkling Water 330ml",
                "quantity": Decimal(24),
                "unit_price": Decimal("2.50"),
                "tax_rate": Decimal(5),
                "net_amount": None,
            }
        ],
        subtotal=Decimal("60.00"),
        tax_amount=Decimal("3.00"),
        total=Decimal("63.00"),
        currency="AED",
    )

    source_text = """
    ORDER DETAILS
    SKU
    DESCRIPTION
    QTY
    UNIT
    UNIT PRICE
    TAX
    LINE TOTAL
    SUP-WAT-330
    Sparkling Water 330ml
    24
    EA
    2.50
    5%
    60.00
    Subtotal
    AED 60.00
    VAT (5%)
    AED 3.00
    TOTAL
    AED 63.00
    """

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_po.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_purchase_order(source_text)

    assert result.line_items[0].net_amount == Decimal("60.00")


def test_extract_purchase_order_does_not_map_line_total_when_subtotal_mismatches():
    expected_po = PurchaseOrder(
        line_items=[
            {
                "description": "Sparkling Water 330ml",
                "net_amount": None,
            }
        ],
        subtotal=Decimal("61.00"),
        tax_amount=Decimal("3.00"),
        total=Decimal("64.00"),
    )

    source_text = """
    DESCRIPTION
    UNIT PRICE
    TAX
    LINE TOTAL
    Sparkling Water 330ml
    2.50
    5%
    60.00
    Subtotal
    AED 61.00
    """

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_po.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_purchase_order(source_text)

    assert result.line_items[0].net_amount is None


def test_extract_invoice_extracts_purchase_order_number():
    expected_invoice = Invoice(
        invoice_number="INV-2026-001",
        purchase_order_number="PO-2026-001",
        total=Decimal("63.00"),
    )

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_invoice.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_invoice("Invoice text")

    assert result.invoice_number == "INV-2026-001"
    assert result.purchase_order_number == "PO-2026-001"


def test_extract_invoice_returns_none_when_purchase_order_number_is_missing():
    expected_invoice = Invoice(
        invoice_number="INV-2026-001",
        total=Decimal("63.00"),
    )

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = expected_invoice.model_dump()

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        result = extract_invoice("Invoice text without PO reference")

    assert result.purchase_order_number is None

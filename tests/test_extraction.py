
from unittest.mock import MagicMock, patch

import pytest

from docuflow.agents.errors import (ExtractionErrorCode, InvoiceExtractionError)
from docuflow.agents.extraction_agent import extract_invoice
from docuflow.models.invoice import Invoice



from datetime import date
from decimal import Decimal

from docuflow.agents.errors import PurchaseOrderExtractionError
from docuflow.agents.extraction_agent import extract_purchase_order
from docuflow.models.purchase_order import PurchaseOrder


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
                "quantity": Decimal("24"),
                "unit_price": Decimal("2.50"),
                "tax_rate": Decimal("5"),
                # "net_amount": Decimal("60.00"),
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
    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        with pytest.raises(PurchaseOrderExtractionError):
            extract_purchase_order("")

    mock_llm.with_structured_output.assert_not_called()


def test_extract_purchase_order_raises_when_llm_fails():
    mock_chain = MagicMock()
    mock_chain.invoke.side_effect = RuntimeError("LLM connection failed")

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(PurchaseOrderExtractionError) as exc_info:
            extract_purchase_order("Purchase order text")

    assert exc_info.value.code == ExtractionErrorCode.LLM_EXTRACTION_FAILED


def test_extract_purchase_order_raises_when_llm_returns_none():
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = None

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        with pytest.raises(PurchaseOrderExtractionError) as exc_info:
            extract_purchase_order("Purchase order text")

    assert exc_info.value.code == ExtractionErrorCode.LLM_EXTRACTION_FAILED


def test_extract_purchase_order_uses_required_schema():
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = {}

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain

        extract_purchase_order("Purchase order text")

    schema = mock_llm.with_structured_output.call_args.args[0]

    assert schema["required"] == list(schema["properties"].keys())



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
    
    
def test_extract_purchase_order_maps_explicit_line_total():
    expected_po = PurchaseOrder(
        po_number="PO-2026-001",
        line_items=[
            {
                "sku": "SUP-WAT-330",
                "description": "Sparkling Water 330ml",
                "quantity": Decimal("24"),
                "unit_price": Decimal("2.50"),
                "tax_rate": Decimal("5"),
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
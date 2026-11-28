from decimal import Decimal
from unittest.mock import MagicMock, patch

from docuflow.agents.extraction_agent import extract_invoice


def extract_with_mocked_llm(document_text: str, result: dict):
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = result

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        return extract_invoice(document_text)


def test_generic_amount_clears_net_and_gross_amounts():
    document_text = """
    Description
    Qty
    Unit Price
    Tax
    Amount

    Laser Printer Model P220
    2
    185.00
    18%
    370.00
    """

    result = {
        "line_items": [
            {
                "description": "Laser Printer Model P220",
                "quantity": "2",
                "unit_price": "185.00",
                "tax_rate": "18",
                "net_amount": "370.00",
                "gross_amount": "547.00",
            }
        ]
    }

    invoice = extract_with_mocked_llm(document_text, result)

    line = invoice.line_items[0]

    assert line.net_amount is None
    assert line.gross_amount is None


def test_explicit_multiline_net_amount_preserves_only_net_amount():
    document_text = """
    Description
    Qty
    Net
    Amount

    Printer
    2
    370.00
    """

    result = {
        "line_items": [
            {
                "description": "Printer",
                "quantity": "2",
                "net_amount": "370.00",
                "gross_amount": "436.60",
            }
        ]
    }

    invoice = extract_with_mocked_llm(document_text, result)

    assert invoice.line_items[0].net_amount == Decimal("370.00")
    assert invoice.line_items[0].gross_amount is None


def test_explicit_gross_amount_preserves_only_gross_amount():
    document_text = """
    Description | Qty | Gross Amount

    Printer
    2
    436.60
    """

    result = {
        "line_items": [
            {
                "description": "Printer",
                "quantity": "2",
                "net_amount": "370.00",
                "gross_amount": "436.60",
            }
        ]
    }

    invoice = extract_with_mocked_llm(document_text, result)

    assert invoice.line_items[0].net_amount is None
    assert invoice.line_items[0].gross_amount == Decimal("436.60")


def test_explicit_gross_worth_is_preserved():
    document_text = """
    Description
    Qty
    Net Worth
    VAT %
    Gross Worth

    Printer
    2
    370.00
    18%
    436.60
    """

    result = {
        "line_items": [
            {
                "description": "Printer",
                "quantity": "2",
                "unit_price": "185.00",
                "tax_rate": "18",
                "net_amount": "370.00",
                "gross_amount": "436.60",
            }
        ]
    }

    invoice = extract_with_mocked_llm(document_text, result)

    assert invoice.line_items[0].net_amount == Decimal("370.00")
    assert invoice.line_items[0].gross_amount == Decimal("436.60")


def test_no_explicit_net_or_gross_column_clears_both_amounts():
    document_text = """
    Description
    Qty
    Unit Price
    Tax Rate

    Printer
    2
    185.00
    18%
    """

    result = {
        "line_items": [
            {
                "description": "Printer",
                "quantity": "2",
                "unit_price": "185.00",
                "tax_rate": "18",
                "net_amount": "370.00",
                "gross_amount": "436.60",
            }
        ]
    }

    invoice = extract_with_mocked_llm(document_text, result)

    assert invoice.line_items[0].net_amount is None
    assert invoice.line_items[0].gross_amount is None


def test_summary_gross_worth_does_not_count_as_line_item_column():
    document_text = """
    Description
    Qty
    Unit Price
    Tax
    Amount

    Printer
    2
    185.00
    18%
    370.00

    SUMMARY
    Net Worth
    VAT
    Gross Worth
    370.00
    66.60
    436.60
    """

    result = {
        "line_items": [
            {
                "description": "Printer",
                "quantity": "2",
                "unit_price": "185.00",
                "tax_rate": "18",
                "net_amount": "370.00",
                "gross_amount": "547.00",
            }
        ]
    }

    invoice = extract_with_mocked_llm(document_text, result)

    assert invoice.line_items[0].net_amount is None
    assert invoice.line_items[0].gross_amount is None


def test_explicit_gross_worth_on_same_header_line():
    document_text = """
    Description | Qty | Net Worth | Gross Worth
    Printer
    2
    370.00
    436.60
    """

    result = {
        "line_items": [
            {
                "description": "Printer",
                "quantity": "2",
                "unit_price": "185.00",
                "net_amount": "370.00",
                "gross_amount": "436.60",
            }
        ]
    }

    invoice = extract_with_mocked_llm(document_text, result)

    assert invoice.line_items[0].net_amount == Decimal("370.00")
    assert invoice.line_items[0].gross_amount == Decimal("436.60")


def test_parenthetical_currency_does_not_hide_explicit_net_amount():
    document_text = """
    Description | Qty | Net Amount (USD)
    Printer
    2
    370.00
    """
    result = {
        "line_items": [
            {
                "description": "Printer",
                "quantity": "2",
                "net_amount": "370.00",
                "gross_amount": "436.60",
            }
        ]
    }

    invoice = extract_with_mocked_llm(document_text, result)

    assert invoice.line_items[0].net_amount == Decimal("370.00")
    assert invoice.line_items[0].gross_amount is None

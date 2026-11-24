from decimal import Decimal
from unittest.mock import MagicMock, patch

from docuflow.agents.extraction_agent import extract_invoice


def extract_with_mocked_llm(document_text: str, result: dict):
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = result

    with patch("docuflow.agents.extraction_agent.llm") as mock_llm:
        mock_llm.with_structured_output.return_value = mock_chain
        return extract_invoice(document_text)


def test_generic_amount_does_not_create_gross_amount():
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

    assert line.net_amount == Decimal("370.00")
    assert line.gross_amount is None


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

    assert invoice.line_items[0].gross_amount == Decimal("436.60")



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

    assert invoice.line_items[0].gross_amount == Decimal("436.60")
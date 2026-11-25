import re
from datetime import date, datetime

from docuflow.agents.errors import (
    ExtractionErrorCode,
    InvoiceExtractionError,
    PurchaseOrderExtractionError,
)
from docuflow.config.prompts import (
    INVOICE_EXTRACTION_SYSTEM_PROMPT,
    PURCHASE_ORDER_EXTRACTION_SYSTEM_PROMPT,
)
from docuflow.ingestion.normalizer import (
    extract_explicit_single_line_total,
    has_explicit_line_item_gross_column,
)

from docuflow.models.invoice import Invoice
from docuflow.models.purchase_order import PurchaseOrder
from docuflow.tools.ollama_client import llm




# from docuflow.agents.errors import (
#     ExtractionErrorCode,
#     InvoiceExtractionError,
# )

# from docuflow.ingestion.normalizer import (
#     has_explicit_line_item_gross_column,
# )

# from docuflow.config.prompts import INVOICE_EXTRACTION_SYSTEM_PROMPT
# from docuflow.models.invoice import Invoice
# from docuflow.tools.ollama_client import llm



# from docuflow.agents.errors import PurchaseOrderExtractionError
# from docuflow.config.prompts import PURCHASE_ORDER_EXTRACTION_SYSTEM_PROMPT
# from docuflow.models.purchase_order import PurchaseOrder


def extract_invoice(text: str) -> Invoice:
    if not text or not text.strip():
        raise InvoiceExtractionError(
            code=ExtractionErrorCode.EMPTY_DOCUMENT_TEXT,
            message="Invoice document text is empty.",
        )

    try:
        schema = Invoice.model_json_schema()
        schema["required"] = list(schema["properties"].keys())

        structured_llm = llm.with_structured_output(schema)

        result = structured_llm.invoke(
            [
                ("system", INVOICE_EXTRACTION_SYSTEM_PROMPT),
                (
                    "human",
                    f"Extract invoice information from this document:\n\n{text}",
                ),
            ]
        )

        if result is None:
            raise InvoiceExtractionError(
                code=ExtractionErrorCode.LLM_EXTRACTION_FAILED,
                message="LLM returned an empty extraction result.",
            )

        # return Invoice.model_validate(result)
        invoice = Invoice.model_validate(result)

        if not has_explicit_line_item_gross_column(text):
            for line_item in invoice.line_items:
                line_item.gross_amount = None

        return invoice

    except InvoiceExtractionError:
        raise

    except Exception as exc:
        raise InvoiceExtractionError(
            code=ExtractionErrorCode.LLM_EXTRACTION_FAILED,
            message="Failed to extract invoice information.",
        ) from exc



# def extract_purchase_order(text: str) -> PurchaseOrder:
#     if not text or not text.strip():
#         raise PurchaseOrderExtractionError(
#             code=ExtractionErrorCode.EMPTY_DOCUMENT_TEXT,
#             message="Purchase order document text is empty.",
#         )

#     try:
#         schema = PurchaseOrder.model_json_schema()
#         schema["required"] = list(schema["properties"].keys())

#         structured_llm = llm.with_structured_output(schema)

#         result = structured_llm.invoke(
#             [
#                 ("system", PURCHASE_ORDER_EXTRACTION_SYSTEM_PROMPT),
#                 (
#                     "human",
#                     f"Extract purchase order information from this document:\n\n{text}",
#                 ),
#             ]
#         )

#         if result is None:
#             raise PurchaseOrderExtractionError(
#                 code=ExtractionErrorCode.LLM_EXTRACTION_FAILED,
#                 message="LLM returned an empty extraction result.",
#             )

#         return PurchaseOrder.model_validate(result)

#     except PurchaseOrderExtractionError:
#         raise

#     except Exception as exc:
#         raise PurchaseOrderExtractionError(
#             code=ExtractionErrorCode.LLM_EXTRACTION_FAILED,
#             message="Failed to extract purchase order information.",
#         ) from exc
        
        
def extract_purchase_order(text: str) -> PurchaseOrder:
    if not text or not text.strip():
        raise PurchaseOrderExtractionError(
            code=ExtractionErrorCode.EMPTY_DOCUMENT_TEXT,
            message="Purchase order document text is empty.",
        )

    try:
        schema = PurchaseOrder.model_json_schema()
        schema["required"] = list(schema["properties"].keys())

        structured_llm = llm.with_structured_output(schema)

        result = structured_llm.invoke(
            [
                ("system", PURCHASE_ORDER_EXTRACTION_SYSTEM_PROMPT),
                (
                    "human",
                    f"Extract purchase order information from this document:\n\n{text}",
                ),
            ]
        )

        if result is None:
            raise PurchaseOrderExtractionError(
                code=ExtractionErrorCode.LLM_EXTRACTION_FAILED,
                message="LLM returned an empty extraction result.",
            )

        po = PurchaseOrder.model_validate(result)

        # Prefer dates explicitly found in the source document.
        po_date = _extract_labeled_date(text, "PO Date")
        delivery_date = _extract_labeled_date(
            text,
            "Requested delivery date",
        )

        if po_date is not None:
            po.po_date = po_date

        if delivery_date is not None:
            po.delivery_date = delivery_date
            
            
        # Map an explicit LINE TOTAL only when financial evidence is consistent.
        if len(po.line_items) == 1:
            # print("zabbbbbbbba=======================", po)
            line_total = extract_explicit_single_line_total(text)

            totals_are_consistent = (
                line_total is not None
                and po.subtotal is not None
                and po.tax_amount is not None
                and po.total is not None
                and line_total == po.subtotal
                and po.subtotal + po.tax_amount == po.total
            )

            if totals_are_consistent:
                po.line_items[0].net_amount = line_total

        return po

    except PurchaseOrderExtractionError:
        raise
    except Exception as exc:
        raise PurchaseOrderExtractionError(
            code=ExtractionErrorCode.LLM_EXTRACTION_FAILED,
            message="Failed to extract purchase order information.",
        ) from exc   

def _extract_labeled_date(text: str, label: str) -> date | None:
    """Extract a date located beside or immediately after a known label."""

    date_pattern = (
        r"(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}"
        r"|\d{4}-\d{2}-\d{2})"
    )

    pattern = (
        rf"(?im)^[ \t]*{re.escape(label)}[ \t]*:?[ \t]*"
        rf"(?:\r?\n[ \t]*)?{date_pattern}"
    )

    match = re.search(pattern, text)

    if not match:
        return None

    raw_date = match.group(1).strip()

    for date_format in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw_date, date_format).date()
        except ValueError:
            continue

    return None
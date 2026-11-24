
from docuflow.agents.errors import (
    ExtractionErrorCode,
    InvoiceExtractionError,
)

from docuflow.ingestion.normalizer import (
    has_explicit_line_item_gross_column,
)

from docuflow.config.prompts import INVOICE_EXTRACTION_SYSTEM_PROMPT
from docuflow.models.invoice import Invoice
from docuflow.tools.ollama_client import llm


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

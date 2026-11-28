import re
import time
from datetime import date, datetime
from json import JSONDecodeError
from typing import Any, NoReturn

import httpx
from langchain_core.exceptions import OutputParserException
from ollama import ResponseError
from pydantic import ValidationError

from docuflow.agents.errors import (
    ExtractionErrorCode,
    InvoiceExtractionError,
    PurchaseOrderExtractionError,
)
from docuflow.config.prompts import (
    INVOICE_EXTRACTION_SYSTEM_PROMPT,
    PURCHASE_ORDER_EXTRACTION_SYSTEM_PROMPT,
)
from docuflow.config.settings import settings
from docuflow.ingestion.normalizer import (
    extract_explicit_single_line_total,
    has_explicit_line_item_gross_column,
    has_explicit_line_item_net_column,
)
from docuflow.models.invoice import Invoice
from docuflow.models.purchase_order import PurchaseOrder
from docuflow.tools.ollama_client import llm

ExtractionErrorType = type[InvoiceExtractionError] | type[PurchaseOrderExtractionError]


def _is_retryable_model_error(error: Exception) -> bool:
    if isinstance(
        error,
        (
            ConnectionError,
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.TimeoutException,
            httpx.ReadError,
            httpx.WriteError,
            httpx.RemoteProtocolError,
        ),
    ):
        return True

    return isinstance(error, ResponseError) and (
        error.status_code == 429 or error.status_code >= 500
    )


def _raise_model_error(
    error: Exception,
    error_type: ExtractionErrorType,
) -> NoReturn:
    if isinstance(
        error,
        (ConnectionError, httpx.ConnectError, httpx.ConnectTimeout),
    ):
        raise error_type(
            code=ExtractionErrorCode.OLLAMA_CONNECTION_FAILED,
            message=f"Could not connect to Ollama: {error}",
        ) from error
    if isinstance(error, ResponseError):
        raise error_type(
            code=ExtractionErrorCode.LLM_MODEL_CALL_FAILED,
            message=f"Ollama model call failed: {error}",
        ) from error
    if isinstance(error, httpx.TimeoutException):
        raise error_type(
            code=ExtractionErrorCode.LLM_MODEL_CALL_FAILED,
            message=f"Ollama model call timed out: {error}",
        ) from error
    if isinstance(error, httpx.RequestError):
        raise error_type(
            code=ExtractionErrorCode.LLM_MODEL_CALL_FAILED,
            message=f"Ollama model request failed: {error}",
        ) from error
    if isinstance(error, (OutputParserException, JSONDecodeError)):
        raise error_type(
            code=ExtractionErrorCode.INVALID_STRUCTURED_OUTPUT,
            message=f"Model returned invalid structured output: {error}",
        ) from error
    raise error_type(
        code=ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR,
        message=f"Unexpected error while invoking the extraction model: {error}",
    ) from error


def _invoke_structured_llm(
    schema: dict[str, Any],
    messages: list[tuple[str, str]],
    error_type: ExtractionErrorType,
) -> Any:
    try:
        structured_llm = llm.with_structured_output(schema)
        for attempt in range(settings.ollama_max_retries + 1):
            try:
                return structured_llm.invoke(messages)
            except Exception as exc:  # noqa: BLE001 - model integration boundary
                if (
                    not _is_retryable_model_error(exc)
                    or attempt >= settings.ollama_max_retries
                ):
                    _raise_model_error(exc, error_type)

                delay = settings.ollama_retry_backoff_seconds * (2**attempt)
                if delay:
                    time.sleep(delay)
    except Exception as exc:
        if isinstance(exc, (InvoiceExtractionError, PurchaseOrderExtractionError)):
            raise
        raise error_type(
            code=ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR,
            message=f"Unexpected error while invoking the extraction model: {exc}",
        ) from exc


def _validate_extraction_result[ModelT: (Invoice, PurchaseOrder)](
    model: type[ModelT],
    result: Any,
    error_type: ExtractionErrorType,
) -> ModelT:
    if not isinstance(result, dict):
        raise error_type(
            code=ExtractionErrorCode.INVALID_STRUCTURED_OUTPUT,
            message=(
                "Model returned invalid structured output: expected an object, "
                f"received {type(result).__name__}."
            ),
        )

    try:
        return model.model_validate(result)
    except ValidationError as exc:
        raise error_type(
            code=ExtractionErrorCode.SCHEMA_VALIDATION_FAILED,
            message=f"Model output failed schema validation: {exc}",
        ) from exc
    except Exception as exc:
        raise error_type(
            code=ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR,
            message=f"Unexpected error while validating model output: {exc}",
        ) from exc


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
        result = _invoke_structured_llm(
            schema,
            [
                ("system", INVOICE_EXTRACTION_SYSTEM_PROMPT),
                (
                    "human",
                    f"Extract invoice information from this document:\n\n{text}",
                ),
            ],
            InvoiceExtractionError,
        )

        invoice = _validate_extraction_result(
            Invoice,
            result,
            InvoiceExtractionError,
        )

        has_net_column = has_explicit_line_item_net_column(text)
        has_gross_column = has_explicit_line_item_gross_column(text)

        for line_item in invoice.line_items:
            if not has_net_column:
                line_item.net_amount = None
            if not has_gross_column:
                line_item.gross_amount = None

        return invoice

    except InvoiceExtractionError:
        raise
    except Exception as exc:
        raise InvoiceExtractionError(
            code=ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR,
            message=f"Unexpected error during invoice extraction: {exc}",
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
        result = _invoke_structured_llm(
            schema,
            [
                ("system", PURCHASE_ORDER_EXTRACTION_SYSTEM_PROMPT),
                (
                    "human",
                    f"Extract purchase order information from this document:\n\n{text}",
                ),
            ],
            PurchaseOrderExtractionError,
        )

        po = _validate_extraction_result(
            PurchaseOrder,
            result,
            PurchaseOrderExtractionError,
        )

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
            code=ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR,
            message=f"Unexpected error during purchase order extraction: {exc}",
        ) from exc


def _extract_labeled_date(text: str, label: str) -> date | None:
    """Extract a date located beside or immediately after a known label."""

    date_pattern = (
        r"(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}"
        r"|\d{1,2}-[A-Za-z]{3,9}-\d{4}"
        r"|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}"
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

    for date_format in (
        "%d %b %Y",
        "%d %B %Y",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%b %d, %Y",
        "%B %d, %Y",
        "%b %d %Y",
        "%B %d %Y",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(raw_date, date_format).date()
        except ValueError:
            continue

    return None

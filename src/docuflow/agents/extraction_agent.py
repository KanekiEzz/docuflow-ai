import time
from dataclasses import dataclass
from json import JSONDecodeError
from typing import Any, NoReturn

import httpx
from langchain_core.exceptions import OutputParserException
from ollama import ResponseError
from pydantic import ValidationError

from docuflow.agents.errors import (
    ExtractionErrorCode,
    InvoiceExtractionError,
)
from docuflow.config.prompts import INVOICE_EXTRACTION_SYSTEM_PROMPT
from docuflow.config.settings import settings
from docuflow.ingestion.normalizer import (
    has_explicit_line_item_gross_column,
    has_explicit_line_item_net_column,
)
from docuflow.models.invoice import Invoice
from docuflow.tools.ollama_client import llm

ExtractionErrorType = type[InvoiceExtractionError]


@dataclass(frozen=True)
class InvoiceExtractionResult:
    invoice: Invoice
    has_explicit_net_column: bool
    has_explicit_gross_column: bool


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
        if isinstance(exc, InvoiceExtractionError):
            raise
        raise error_type(
            code=ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR,
            message=f"Unexpected error while invoking the extraction model: {exc}",
        ) from exc


def _validate_extraction_result(
    model: type[Invoice],
    result: Any,
    error_type: ExtractionErrorType,
) -> Invoice:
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


def extract_invoice(text: str) -> Invoice:
    return extract_invoice_with_context(text).invoice


def extract_invoice_with_context(text: str) -> InvoiceExtractionResult:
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

        has_explicit_net_column = has_explicit_line_item_net_column(text)
        has_explicit_gross_column = has_explicit_line_item_gross_column(text)

        for line_item in invoice.line_items:
            if not has_explicit_net_column:
                line_item.net_amount = None
            if not has_explicit_gross_column:
                line_item.gross_amount = None

        return InvoiceExtractionResult(
            invoice=invoice,
            has_explicit_net_column=has_explicit_net_column,
            has_explicit_gross_column=has_explicit_gross_column,
        )

    except InvoiceExtractionError:
        raise
    except Exception as exc:
        raise InvoiceExtractionError(
            code=ExtractionErrorCode.EXTRACTION_INTERNAL_ERROR,
            message=f"Unexpected error during invoice extraction: {exc}",
        ) from exc

from enum import StrEnum


class ExtractionErrorCode(StrEnum):
    EMPTY_DOCUMENT_TEXT = "EMPTY_DOCUMENT_TEXT"
    OLLAMA_CONNECTION_FAILED = "OLLAMA_CONNECTION_FAILED"
    LLM_MODEL_CALL_FAILED = "LLM_MODEL_CALL_FAILED"
    INVALID_STRUCTURED_OUTPUT = "INVALID_STRUCTURED_OUTPUT"
    SCHEMA_VALIDATION_FAILED = "SCHEMA_VALIDATION_FAILED"
    EXTRACTION_INTERNAL_ERROR = "EXTRACTION_INTERNAL_ERROR"
    LLM_EXTRACTION_FAILED = "LLM_EXTRACTION_FAILED"


class InvoiceExtractionError(Exception):
    def __init__(self, code: ExtractionErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code.value}: {message}")


class PurchaseOrderExtractionError(Exception):
    def __init__(self, code: ExtractionErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code.value}: {message}")

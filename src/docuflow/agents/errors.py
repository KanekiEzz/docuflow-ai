
from enum import StrEnum


class ExtractionErrorCode(StrEnum):
    EMPTY_DOCUMENT_TEXT = "EMPTY_DOCUMENT_TEXT"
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
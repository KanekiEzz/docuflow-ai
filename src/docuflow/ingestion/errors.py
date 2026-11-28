from enum import StrEnum


class IngestionErrorCode(StrEnum):
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    EMPTY_FILE = "EMPTY_FILE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    INVALID_PDF_HEADER = "INVALID_PDF_HEADER"
    PDF_PARSE_ERROR = "PDF_PARSE_ERROR"
    PDF_ENCRYPTED = "PDF_ENCRYPTED"
    PDF_TOO_MANY_PAGES = "PDF_TOO_MANY_PAGES"
    PDF_PAGE_DIMENSION_LIMIT_EXCEEDED = "PDF_PAGE_DIMENSION_LIMIT_EXCEEDED"
    PDF_RENDER_PIXEL_LIMIT_EXCEEDED = "PDF_RENDER_PIXEL_LIMIT_EXCEEDED"
    DOCUMENT_PROCESSING_FAILED = "DOCUMENT_PROCESSING_FAILED"
    OCR_FAILED = "OCR_FAILED"


class DocumentProcessingError(Exception):
    def __init__(self, code: IngestionErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code.value}: {message}")

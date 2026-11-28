from pathlib import Path

from pydantic import BaseModel

from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.models.document import Document

DEFAULT_MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024


class FileValidationResult(BaseModel):
    is_valid: bool
    file_path: Path
    file_size_bytes: int | None = None
    error_code: IngestionErrorCode | None = None
    error_message: str | None = None


def validate_file(
    file_path: str | Path, max_size_bytes: int = DEFAULT_MAX_FILE_SIZE_BYTES
) -> FileValidationResult:
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        return FileValidationResult(
            is_valid=False,
            file_path=path,
            error_code=IngestionErrorCode.FILE_NOT_FOUND,
            error_message="File does not exist.",
        )

    if path.suffix.lower() != ".pdf":
        return FileValidationResult(
            is_valid=False,
            file_path=path,
            error_code=IngestionErrorCode.UNSUPPORTED_FILE_TYPE,
            error_message="Only PDF files are supported.",
        )

    file_size = path.stat().st_size

    if file_size == 0:
        return FileValidationResult(
            is_valid=False,
            file_path=path,
            file_size_bytes=0,
            error_code=IngestionErrorCode.EMPTY_FILE,
            error_message="PDF file is empty (0 bytes).",
        )

    if file_size > max_size_bytes:
        return FileValidationResult(
            is_valid=False,
            file_path=path,
            file_size_bytes=file_size,
            error_code=IngestionErrorCode.FILE_TOO_LARGE,
            error_message="File exceeds the maximum allowed size.",
        )

    with path.open("rb") as file:
        header = file.read(5)

    if header != b"%PDF-":
        return FileValidationResult(
            is_valid=False,
            file_path=path,
            file_size_bytes=file_size,
            error_code=IngestionErrorCode.INVALID_PDF_HEADER,
            error_message="File does not have a valid PDF header.",
        )

    return FileValidationResult(
        is_valid=True,
        file_path=path,
        file_size_bytes=file_size,
    )


def create_document(
    file_path: str | Path,
) -> tuple[Document | None, FileValidationResult]:
    result = validate_file(file_path)

    if not result.is_valid:
        return None, result

    document = Document(
        filename=result.file_path.name,
        file_path=result.file_path,
        file_size_bytes=result.file_size_bytes,
    )

    return document, result

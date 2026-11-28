from pathlib import Path

from pydantic import BaseModel, Field

from docuflow.config.settings import settings
from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.file_validator import create_document
from docuflow.ingestion.ocr import OCRPageResult, perform_ocr
from docuflow.ingestion.pdf_parser import parse_pdf
from docuflow.models.document import Document, DocumentStatus


class IngestionResult(BaseModel):
    is_success: bool
    filename: str | None = None
    document: Document | None = None
    text: str = ""
    page_count: int = 0
    used_ocr: bool = False
    ocr_pages: list[OCRPageResult] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)
    error_code: IngestionErrorCode | None = None
    error_message: str | None = None


class BatchIngestionResult(BaseModel):
    directory: Path
    is_success: bool
    results: list[IngestionResult] = Field(default_factory=list)
    error_message: str | None = None

    @property
    def total_count(self) -> int:
        return len(self.results)

    @property
    def successful_count(self) -> int:
        return sum(result.is_success for result in self.results)

    @property
    def failed_count(self) -> int:
        return sum(not result.is_success for result in self.results)


def load_document(file_path: str | Path) -> IngestionResult:
    """Validate, parse, and extract text from a single PDF."""

    document, validation = create_document(file_path)

    if not validation.is_valid or document is None:
        return IngestionResult(
            is_success=False,
            filename=Path(file_path).name,
            error_code=validation.error_code,
            error_message=validation.error_message,
        )

    pdf_result = parse_pdf(file_path)

    if not pdf_result.is_success:
        document.status = DocumentStatus.FAILED
        document.errors.append(pdf_result.error_message or "PDF parsing failed.")

        return IngestionResult(
            is_success=False,
            filename=document.filename,
            document=document,
            error_code=pdf_result.error_code,
            error_message=pdf_result.error_message,
        )

    pages_text = {page.page_number: page.text for page in pdf_result.pages}

    pages_needing_ocr = [
        page.page_number for page in pdf_result.pages if page.needs_ocr
    ]

    used_ocr = bool(pages_needing_ocr)
    ocr_pages: list[OCRPageResult] = []

    if used_ocr:
        ocr_result = perform_ocr(
            file_path,
            page_numbers=pages_needing_ocr,
        )

        if not ocr_result.is_success:
            document.status = DocumentStatus.FAILED
            document.errors.append(ocr_result.error_message or "OCR processing failed.")

            return IngestionResult(
                is_success=False,
                filename=document.filename,
                document=document,
                used_ocr=True,
                error_code=(ocr_result.error_code or IngestionErrorCode.OCR_FAILED),
                error_message=ocr_result.error_message,
                page_count=pdf_result.page_count,
                metadata=pdf_result.metadata,
            )

        ocr_pages = ocr_result.pages
        for page in ocr_result.pages:
            pages_text[page.page_number] = page.text

    extracted_text = "\n\n".join(
        pages_text.get(page_number, "")
        for page_number in range(1, pdf_result.page_count + 1)
    ).strip()

    confidence_by_page = {
        page.page_number: page.average_confidence for page in ocr_pages
    }
    low_confidence_or_unavailable_pages = [
        page_number
        for page_number in pages_needing_ocr
        if (
            confidence_by_page.get(page_number) is None
            or confidence_by_page[page_number]
            < settings.ocr_review_confidence_threshold
        )
    ]
    needs_review = not extracted_text or bool(low_confidence_or_unavailable_pages)
    document.status = (
        DocumentStatus.NEEDS_REVIEW if needs_review else DocumentStatus.PARSED
    )

    return IngestionResult(
        is_success=True,
        filename=document.filename,
        document=document,
        text=extracted_text,
        page_count=pdf_result.page_count,
        used_ocr=used_ocr,
        ocr_pages=ocr_pages,
        metadata=pdf_result.metadata,
    )


def load_documents(directory: str | Path) -> BatchIngestionResult:
    """Process every PDF in a directory independently."""

    directory_path = Path(directory)

    if not directory_path.exists() or not directory_path.is_dir():
        return BatchIngestionResult(
            directory=directory_path,
            is_success=False,
            error_message="Directory does not exist or is not a directory.",
        )

    # Find PDF files only, ignoring other file types.
    pdf_files = sorted(
        file_path
        for file_path in directory_path.iterdir()
        if file_path.is_file() and file_path.suffix.lower() == ".pdf"
    )

    if not pdf_files:
        return BatchIngestionResult(
            directory=directory_path,
            is_success=False,
            error_message="No PDF files found in the directory.",
        )

    results: list[IngestionResult] = []

    for pdf_path in pdf_files:
        try:
            result = load_document(pdf_path)
        except Exception as exc:  # noqa: BLE001 - isolate failures per file
            # An unexpected error in one file must not stop the batch.
            result = IngestionResult(
                is_success=False,
                filename=pdf_path.name,
                error_code=IngestionErrorCode.DOCUMENT_PROCESSING_FAILED,
                error_message=f"Unexpected processing error: {exc}",
            )

        if result.filename is None:
            result.filename = pdf_path.name

        results.append(result)

    return BatchIngestionResult(
        directory=directory_path,
        is_success=all(result.is_success for result in results),
        results=results,
    )

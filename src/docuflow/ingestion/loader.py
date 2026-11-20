
from pathlib import Path

from pydantic import BaseModel, Field

from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.file_validator import create_document
from docuflow.ingestion.ocr import perform_ocr
from docuflow.ingestion.pdf_parser import parse_pdf
from docuflow.models.document import Document, DocumentStatus


class IngestionResult(BaseModel):
    is_success: bool
    document: Document | None = None
    text: str = ""
    page_count: int = 0
    used_ocr: bool = False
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

    # Step 1: Validate the PDF and create its document record.
    document, validation = create_document(file_path)

    if not validation.is_valid or document is None:
        return IngestionResult(
            is_success=False,
            error_code=validation.error_code,
            error_message=validation.error_message,
        )

    # Step 2: Extract embedded text using PyMuPDF.
    pdf_result = parse_pdf(file_path)

    if not pdf_result.is_success:
        document.status = DocumentStatus.FAILED
        document.errors.append(pdf_result.error_message or "PDF parsing failed.")

        return IngestionResult(
            is_success=False,
            document=document,
            error_code=pdf_result.error_code,
            error_message=pdf_result.error_message,
        )

    # Step 3: If no embedded text exists, use PaddleOCR.
    if pdf_result.needs_ocr:
        ocr_result = perform_ocr(file_path)

        if not ocr_result.is_success:
            document.status = DocumentStatus.FAILED
            document.errors.append(
                ocr_result.error_message or "OCR processing failed."
            )

            return IngestionResult(
                is_success=False,
                document=document,
                used_ocr=True,
                error_code=ocr_result.error_code or IngestionErrorCode.OCR_FAILED,
                error_message=ocr_result.error_message,
                page_count=pdf_result.page_count,
                metadata=pdf_result.metadata,
            )

        extracted_text = ocr_result.text
        page_count = ocr_result.page_count
        used_ocr = True

    else:
        extracted_text = pdf_result.text
        page_count = pdf_result.page_count
        used_ocr = False

    # Step 4: Update document status.
    document.status = (
        DocumentStatus.PARSED
        if extracted_text.strip()
        else DocumentStatus.NEEDS_REVIEW
    )

    return IngestionResult(
        is_success=True,
        document=document,
        text=extracted_text,
        page_count=page_count,
        used_ocr=used_ocr,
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
        except Exception as exc:
            # An unexpected error in one file must not stop the batch.
            result = IngestionResult(
                is_success=False,
                error_message=f"Unexpected processing error: {exc}",
            )

        results.append(result)

    return BatchIngestionResult(
        directory=directory_path,
        is_success=all(result.is_success for result in results),
        results=results,
    )
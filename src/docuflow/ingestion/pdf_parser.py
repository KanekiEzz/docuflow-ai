from pathlib import Path

import pymupdf
from pydantic import BaseModel, Field

from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.pdf_limits import check_pdf_resources


class PDFPageText(BaseModel):
    page_number: int
    text: str = ""
    needs_ocr: bool = False


class PDFParseResult(BaseModel):
    is_success: bool
    file_path: Path
    text: str = ""
    page_count: int = 0
    pages: list[PDFPageText] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)
    needs_ocr: bool = False
    error_code: IngestionErrorCode | None = None
    error_message: str | None = None


def parse_pdf(file_path: str | Path) -> PDFParseResult:
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        return PDFParseResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.FILE_NOT_FOUND,
            error_message="PDF file does not exist.",
        )

    try:
        with pymupdf.open(path) as pdf:
            if pdf.needs_pass:
                return PDFParseResult(
                    is_success=False,
                    file_path=path,
                    error_code=IngestionErrorCode.PDF_ENCRYPTED,
                    error_message="PDF requires a password.",
                )

            resource_violation = check_pdf_resources(pdf)
            if resource_violation is not None:
                return PDFParseResult(
                    is_success=False,
                    file_path=path,
                    error_code=resource_violation.error_code,
                    error_message=resource_violation.message,
                )

            pages: list[PDFPageText] = []
            for index, page in enumerate(pdf):
                page_text = page.get_text("text").strip()
                pages.append(
                    PDFPageText(
                        page_number=index + 1,
                        text=page_text,
                        needs_ocr=not bool(page_text),
                    )
                )

            extracted_text = "\n".join(page.text for page in pages if page.text)

            return PDFParseResult(
                is_success=True,
                file_path=path,
                text=extracted_text,
                page_count=pdf.page_count,
                pages=pages,
                metadata=pdf.metadata or {},
                needs_ocr=any(page.needs_ocr for page in pages),
            )

    except FileNotFoundError:
        return PDFParseResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.FILE_NOT_FOUND,
            error_message="PDF file does not exist.",
        )

    except Exception as exc:  # noqa: BLE001 - PDF parser integration boundary
        return PDFParseResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.PDF_PARSE_ERROR,
            error_message=str(exc),
        )

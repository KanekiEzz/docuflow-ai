
from pathlib import Path

import pymupdf
from pydantic import BaseModel, Field

from docuflow.ingestion.errors import IngestionErrorCode


class PDFParseResult(BaseModel):
    is_success: bool
    file_path: Path
    text: str = ""
    page_count: int = 0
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

            pages_text = [
                page.get_text("text")
                for page in pdf
            ]

            extracted_text = "\n".join(pages_text).strip()

            return PDFParseResult(
                is_success=True,
                file_path=path,
                text=extracted_text,
                page_count=pdf.page_count,
                metadata=pdf.metadata or {},
                needs_ocr=not bool(extracted_text),
            )

    except FileNotFoundError:
        return PDFParseResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.FILE_NOT_FOUND,
            error_message="PDF file does not exist.",
        )

    except Exception as exc:
        return PDFParseResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.PDF_PARSE_ERROR,
            error_message=str(exc),
        )

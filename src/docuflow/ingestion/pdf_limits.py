from dataclasses import dataclass
from math import ceil

import pymupdf

from docuflow.config.settings import settings
from docuflow.ingestion.errors import IngestionErrorCode


@dataclass(frozen=True)
class PDFResourceViolation:
    error_code: IngestionErrorCode
    message: str


def check_pdf_resources(
    pdf: pymupdf.Document,
    *,
    dpi: int | None = None,
    page_numbers: set[int] | None = None,
) -> PDFResourceViolation | None:
    """Check page-count, page-dimension, and optional render-pixel limits."""
    if pdf.page_count > settings.max_pdf_pages:
        return PDFResourceViolation(
            error_code=IngestionErrorCode.PDF_TOO_MANY_PAGES,
            message=(
                f"PDF has {pdf.page_count} pages; the limit is "
                f"{settings.max_pdf_pages}."
            ),
        )

    rendered_pixels = 0

    for page_number, page in enumerate(pdf, start=1):
        rect = page.rect
        if (
            rect.width > settings.max_pdf_page_dimension_points
            or rect.height > settings.max_pdf_page_dimension_points
        ):
            return PDFResourceViolation(
                error_code=IngestionErrorCode.PDF_PAGE_DIMENSION_LIMIT_EXCEEDED,
                message=(
                    f"PDF page {page_number} dimensions exceed the "
                    f"{settings.max_pdf_page_dimension_points}-point limit."
                ),
            )

        if dpi is None or (
            page_numbers is not None and page_number not in page_numbers
        ):
            continue

        page_width_pixels = ceil(rect.width * dpi / 72)
        page_height_pixels = ceil(rect.height * dpi / 72)
        rendered_pixels += page_width_pixels * page_height_pixels

        if rendered_pixels > settings.max_pdf_rendered_pixels:
            return PDFResourceViolation(
                error_code=IngestionErrorCode.PDF_RENDER_PIXEL_LIMIT_EXCEEDED,
                message=(
                    "PDF pages selected for OCR exceed the "
                    f"{settings.max_pdf_rendered_pixels}-pixel render limit."
                ),
            )

    return None

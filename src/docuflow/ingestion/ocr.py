from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from paddleocr import PaddleOCR
from pydantic import BaseModel, Field

from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.pdf_limits import check_pdf_resources

DEFAULT_OCR_DPI = 200


class OCRTextBlock(BaseModel):
    text: str
    confidence: float | None = None
    bounding_box: list[float] | None = None


class OCRPageResult(BaseModel):
    page_number: int
    text: str = ""
    average_confidence: float | None = None
    blocks: list[OCRTextBlock] = Field(default_factory=list)


class OCRDocumentResult(BaseModel):
    is_success: bool
    file_path: Path
    page_count: int = 0
    text: str = ""
    pages: list[OCRPageResult] = Field(default_factory=list)
    error_code: IngestionErrorCode | None = None
    error_message: str | None = None


@lru_cache(maxsize=1)
def _get_ocr_engine() -> PaddleOCR:
    """Initialize PaddleOCR once and reuse the model."""
    return PaddleOCR(
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )


def _render_page(page: pymupdf.Page, dpi: int) -> np.ndarray:
    """Render a PDF page as an RGB NumPy image."""
    pixmap = page.get_pixmap(
        dpi=dpi,
        colorspace=pymupdf.csRGB,
        alpha=False,
    )

    return np.frombuffer(
        pixmap.samples,
        dtype=np.uint8,
    ).reshape(pixmap.height, pixmap.width, pixmap.n)


def _parse_prediction(result: Any, page_number: int) -> OCRPageResult:
    """Convert PaddleOCR output into our application schema."""
    raw_result = getattr(result, "json", None)

    if not isinstance(raw_result, dict):
        # raise ValueError("Unexpected PaddleOCR result format.")
        raise TypeError("Unexpected PaddleOCR result format.")

    data = raw_result.get("res", raw_result)

    texts = data.get("rec_texts", [])
    scores = data.get("rec_scores", [])
    boxes = data.get("rec_boxes", [])

    blocks: list[OCRTextBlock] = []

    for index, text in enumerate(texts):
        if not text or not str(text).strip():
            continue

        confidence = float(scores[index]) if index < len(scores) else None

        bounding_box = (
            [float(value) for value in boxes[index]] if index < len(boxes) else None
        )

        blocks.append(
            OCRTextBlock(
                text=str(text).strip(),
                confidence=confidence,
                bounding_box=bounding_box,
            )
        )

    page_text = "\n".join(block.text for block in blocks)

    confidence_scores = [block.confidence for block in blocks]
    average_confidence = (
        sum(confidence_scores) / len(confidence_scores)
        if confidence_scores and all(score is not None for score in confidence_scores)
        else None
    )

    return OCRPageResult(
        page_number=page_number,
        text=page_text,
        average_confidence=average_confidence,
        blocks=blocks,
    )


def perform_ocr(
    file_path: str | Path,
    dpi: int = DEFAULT_OCR_DPI,
    engine: Any | None = None,
    page_numbers: list[int] | None = None,
) -> OCRDocumentResult:
    """Run OCR on every page or on selected 1-based page numbers."""
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        return OCRDocumentResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.FILE_NOT_FOUND,
            error_message="PDF file does not exist.",
        )

    if dpi <= 0:
        raise ValueError("DPI must be greater than zero.")

    try:
        pdf = pymupdf.open(path)
    except Exception as exc:  # noqa: BLE001 - PDF/OCR integration boundary
        return OCRDocumentResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.PDF_PARSE_ERROR,
            error_message=str(exc),
        )

    try:
        with pdf:
            if pdf.needs_pass:
                return OCRDocumentResult(
                    is_success=False,
                    file_path=path,
                    error_code=IngestionErrorCode.PDF_ENCRYPTED,
                    error_message="PDF requires a password.",
                )

            selected_pages = (
                set(page_numbers)
                if page_numbers is not None
                else set(range(1, pdf.page_count + 1))
            )

            if any(number < 1 or number > pdf.page_count for number in selected_pages):
                raise ValueError("Page numbers must be within the PDF page range.")

            resource_violation = check_pdf_resources(
                pdf,
                dpi=dpi,
                page_numbers=selected_pages,
            )
            if resource_violation is not None:
                return OCRDocumentResult(
                    is_success=False,
                    file_path=path,
                    page_count=pdf.page_count,
                    error_code=resource_violation.error_code,
                    error_message=resource_violation.message,
                )

            ocr_engine = engine if engine is not None else _get_ocr_engine()
            page_results: list[OCRPageResult] = []

            for page_number in sorted(selected_pages):
                page = pdf[page_number - 1]
                image = _render_page(page, dpi)
                predictions = ocr_engine.predict(input=image)

                page_predictions = list(predictions)
                if not page_predictions:
                    page_results.append(OCRPageResult(page_number=page_number))
                    continue

                for prediction in page_predictions:
                    page_results.append(
                        _parse_prediction(prediction, page_number=page_number)
                    )

            full_text = "\n\n".join(page.text for page in page_results if page.text)

            return OCRDocumentResult(
                is_success=True,
                file_path=path,
                page_count=pdf.page_count,
                text=full_text,
                pages=page_results,
            )

    except Exception as exc:  # noqa: BLE001 - PDF/OCR integration boundary
        return OCRDocumentResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.OCR_FAILED,
            error_message=str(exc),
        )

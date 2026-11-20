
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from paddleocr import PaddleOCR
from pydantic import BaseModel, Field

from docuflow.ingestion.errors import IngestionErrorCode


DEFAULT_OCR_DPI = 200


class OCRTextBlock(BaseModel):
    text: str
    confidence: float
    bounding_box: list[float] | None = None


class OCRPageResult(BaseModel):
    page_number: int
    text: str = ""
    average_confidence: float = 0.0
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
        raise ValueError("Unexpected PaddleOCR result format.")

    data = raw_result.get("res", raw_result)

    texts = data.get("rec_texts", [])
    scores = data.get("rec_scores", [])
    boxes = data.get("rec_boxes", [])

    blocks: list[OCRTextBlock] = []

    for index, text in enumerate(texts):
        if not text or not str(text).strip():
            continue

        confidence = (
            float(scores[index])
            if index < len(scores)
            else 0.0
        )

        bounding_box = (
            [float(value) for value in boxes[index]]
            if index < len(boxes)
            else None
        )

        blocks.append(
            OCRTextBlock(
                text=str(text).strip(),
                confidence=confidence,
                bounding_box=bounding_box,
            )
        )

    page_text = "\n".join(block.text for block in blocks)

    average_confidence = (
        sum(block.confidence for block in blocks) / len(blocks)
        if blocks
        else 0.0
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
) -> OCRDocumentResult:
    """Run OCR on every page of a PDF document."""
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
    except Exception as exc:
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

            ocr_engine = (
                engine if engine is not None else _get_ocr_engine()
            )

            page_results: list[OCRPageResult] = []

            for page_index, page in enumerate(pdf):
                image = _render_page(page, dpi)
                predictions = ocr_engine.predict(input=image)

                for prediction in predictions:
                    page_results.append(
                        _parse_prediction(
                            prediction,
                            page_number=page_index + 1,
                        )
                    )

            full_text = "\n\n".join(
                page.text for page in page_results if page.text
            )

            return OCRDocumentResult(
                is_success=True,
                file_path=path,
                page_count=pdf.page_count,
                text=full_text,
                pages=page_results,
            )

    except Exception as exc:
        return OCRDocumentResult(
            is_success=False,
            file_path=path,
            error_code=IngestionErrorCode.OCR_FAILED,
            error_message=str(exc),
        )

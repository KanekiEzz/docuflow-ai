
from types import SimpleNamespace

import numpy as np
import pymupdf

from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.ocr import perform_ocr


class FakeOCREngine:
    def __init__(self, predictions=None):
        self.predictions = predictions or []
        self.received_images = []

    def predict(self, input):
        self.received_images.append(input)
        return self.predictions


def make_prediction():
    return SimpleNamespace(
        json={
            "res": {
                "rec_texts": ["Invoice Number: INV-001", "Total: 1500.00"],
                "rec_scores": [0.98, 0.95],
                "rec_boxes": [
                    [10, 20, 200, 50],
                    [10, 60, 200, 90],
                ],
            }
        }
    )


def create_pdf(path):
    document = pymupdf.open()
    document.new_page(width=595, height=842)
    document.save(path)
    document.close()


def test_perform_ocr_extracts_text_from_pdf(tmp_path):
    pdf_path = tmp_path / "invoice.pdf"
    create_pdf(pdf_path)

    engine = FakeOCREngine([make_prediction()])

    result = perform_ocr(pdf_path, engine=engine)

    assert result.is_success is True
    assert result.page_count == 1
    assert "INV-001" in result.text
    assert "1500.00" in result.text
    assert len(result.pages[0].blocks) == 2
    assert result.pages[0].average_confidence == 0.965


def test_perform_ocr_renders_page_as_rgb_image(tmp_path):
    pdf_path = tmp_path / "invoice.pdf"
    create_pdf(pdf_path)

    engine = FakeOCREngine([make_prediction()])

    perform_ocr(pdf_path, engine=engine)

    image = engine.received_images[0]

    assert isinstance(image, np.ndarray)
    assert image.ndim == 3
    assert image.shape[2] == 3
    assert image.dtype == np.uint8


def test_perform_ocr_handles_missing_file(tmp_path):
    result = perform_ocr(tmp_path / "missing.pdf", engine=FakeOCREngine())

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.FILE_NOT_FOUND


def test_perform_ocr_handles_engine_failure(tmp_path):
    pdf_path = tmp_path / "/Users/kaneki/kaneki/docuflow-ai/data/invoices/invoice_51109301.pdf"
    create_pdf(pdf_path)

    class BrokenEngine:
        def predict(self, input):
            raise RuntimeError("OCR engine failed")

    result = perform_ocr(pdf_path, engine=BrokenEngine())

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.OCR_FAILED

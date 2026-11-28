from types import SimpleNamespace

import numpy as np
import pymupdf

from docuflow.config.settings import settings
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


def test_perform_ocr_marks_missing_confidence_as_unavailable(tmp_path):
    pdf_path = tmp_path / "missing_confidence.pdf"
    create_pdf(pdf_path)
    prediction = SimpleNamespace(json={"res": {"rec_texts": ["Some recognized text"]}})

    result = perform_ocr(pdf_path, engine=FakeOCREngine([prediction]))

    assert result.is_success is True
    assert result.pages[0].average_confidence is None
    assert result.pages[0].blocks[0].confidence is None


def test_perform_ocr_returns_page_with_unavailable_confidence_without_text(
    tmp_path,
):
    pdf_path = tmp_path / "empty_prediction.pdf"
    create_pdf(pdf_path)

    result = perform_ocr(pdf_path, engine=FakeOCREngine())

    assert result.is_success is True
    assert len(result.pages) == 1
    assert result.pages[0].page_number == 1
    assert result.pages[0].average_confidence is None


def test_perform_ocr_processes_all_pages_when_page_numbers_are_omitted(
    tmp_path,
):
    pdf_path = tmp_path / "multi_page.pdf"
    pdf = pymupdf.open()
    pdf.new_page(width=595, height=842)
    pdf.new_page(width=595, height=842)
    pdf.save(pdf_path)
    pdf.close()

    engine = FakeOCREngine([make_prediction()])

    result = perform_ocr(pdf_path, engine=engine)

    assert result.is_success is True
    assert len(engine.received_images) == 2
    assert [page.page_number for page in result.pages] == [1, 2]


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
    pdf_path = tmp_path / "invoice_engine_failure.pdf"
    create_pdf(pdf_path)

    class BrokenEngine:
        def predict(self, input):
            raise RuntimeError("OCR engine failed")

    result = perform_ocr(pdf_path, engine=BrokenEngine())

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.OCR_FAILED


def test_perform_ocr_processes_only_selected_pages(tmp_path):
    pdf_path = tmp_path / "multi_page.pdf"

    pdf = pymupdf.open()
    for _ in range(3):
        pdf.new_page(width=595, height=842)
    pdf.save(pdf_path)
    pdf.close()

    fake_engine = FakeOCREngine(predictions=[make_prediction()])

    result = perform_ocr(
        pdf_path,
        engine=fake_engine,
        page_numbers=[2],
    )

    assert result.is_success is True
    assert result.page_count == 3
    assert len(fake_engine.received_images) == 1
    assert len(result.pages) == 1
    assert result.pages[0].page_number == 2
    assert "INV-001" in result.text


def test_perform_ocr_rejects_excessive_rendered_pixel_budget(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "render_budget.pdf"
    pdf = pymupdf.open()
    pdf.new_page(width=72, height=72)
    pdf.save(pdf_path)
    pdf.close()
    engine = FakeOCREngine([make_prediction()])
    monkeypatch.setattr(settings, "max_pdf_rendered_pixels", 5183)

    result = perform_ocr(pdf_path, dpi=72, engine=engine)

    assert result.is_success is False
    assert result.error_code == IngestionErrorCode.PDF_RENDER_PIXEL_LIMIT_EXCEEDED
    assert engine.received_images == []


def test_perform_ocr_accepts_rendered_pixel_budget_boundary(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "render_budget_boundary.pdf"
    pdf = pymupdf.open()
    pdf.new_page(width=72, height=72)
    pdf.save(pdf_path)
    pdf.close()
    engine = FakeOCREngine([make_prediction()])
    monkeypatch.setattr(settings, "max_pdf_rendered_pixels", 5184)

    result = perform_ocr(pdf_path, dpi=72, engine=engine)

    assert result.is_success is True
    assert len(engine.received_images) == 1

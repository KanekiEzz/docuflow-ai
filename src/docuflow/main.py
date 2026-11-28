import asyncio
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

from docuflow.ingestion.errors import IngestionErrorCode
from docuflow.ingestion.file_validator import DEFAULT_MAX_FILE_SIZE_BYTES
from docuflow.ingestion.loader import load_document
from docuflow.ingestion.ocr import OCRPageResult
from docuflow.models.document import DocumentStatus


class DocumentIngestionResponse(BaseModel):
    is_success: bool
    filename: str
    document_status: DocumentStatus | None = None
    text: str = ""
    page_count: int = 0
    used_ocr: bool = False
    ocr_pages: list[OCRPageResult] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    error_code: IngestionErrorCode | None = None
    error_message: str | None = None


app = FastAPI(title="DocuFlow AI")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/documents/ingest",
    response_model=DocumentIngestionResponse,
)
async def ingest_pdf(
    request: Request,
    filename: str = Query(min_length=1),
) -> DocumentIngestionResponse:
    display_filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if not display_filename or Path(display_filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=422,
            detail="filename must be a PDF filename.",
        )

    upload_path: Path | None = None
    try:
        with NamedTemporaryFile(suffix=".pdf", delete=False) as upload:
            upload_path = Path(upload.name)
            received_bytes = 0
            async for chunk in request.stream():
                received_bytes += len(chunk)
                if received_bytes > DEFAULT_MAX_FILE_SIZE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF exceeds the maximum allowed file size.",
                    )
                upload.write(chunk)

        result = await asyncio.to_thread(load_document, upload_path)

        return DocumentIngestionResponse(
            is_success=result.is_success,
            filename=display_filename,
            document_status=(
                result.document.status if result.document is not None else None
            ),
            text=result.text,
            page_count=result.page_count,
            used_ocr=result.used_ocr,
            ocr_pages=result.ocr_pages,
            metadata=result.metadata,
            error_code=result.error_code,
            error_message=result.error_message,
        )
    finally:
        if upload_path is not None:
            upload_path.unlink(missing_ok=True)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)

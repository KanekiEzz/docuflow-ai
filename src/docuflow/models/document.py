from enum import StrEnum
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field


class DocumentType(StrEnum):
    INVOICE = "invoice"
    PURCHASE_ORDER = "purchase_order"
    UNKNOWN = "unknown"


class DocumentStatus(StrEnum):
    RECEIVED = "received"
    REJECTED = "rejected"
    READY_FOR_PARSING = "ready_for_parsing"
    PARSED = "parsed"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class Document(BaseModel):
    document_id: str = Field(default_factory=lambda: str(uuid4()))
    filename: str
    file_path: Path
    document_type: DocumentType = DocumentType.UNKNOWN
    status: DocumentStatus = DocumentStatus.RECEIVED
    file_size_bytes: int | None = None
    errors: list[str] = Field(default_factory=list)

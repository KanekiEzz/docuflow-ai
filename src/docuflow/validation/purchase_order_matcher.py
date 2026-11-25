from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum


DEFAULT_TOLERANCE = Decimal("0.01")


class MatchStatus(StrEnum):
    MATCHED = "matched"
    MISMATCH = "mismatch"
    NEEDS_REVIEW = "needs_review"


@dataclass
class MatchFinding:
    code: str
    field: str
    message: str
    invoice_value: str | Decimal | None = None
    po_value: str | Decimal | None = None
    difference: Decimal | None = None


@dataclass
class PurchaseOrderMatchResult:
    status: MatchStatus
    findings: list[MatchFinding] = field(default_factory=list)

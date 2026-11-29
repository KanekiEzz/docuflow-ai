from pydantic import BaseModel

from docuflow.evaluation.dataset import EvaluationCase
from docuflow.evaluation.metrics import AccuracyScore, accuracy_score, field_accuracy
from docuflow.models.invoice import Invoice
from docuflow.validation.invoice_validator import ValidationStatus


class EvaluationOutcome(BaseModel):
    case_id: str
    invoice: Invoice | None
    validation_status: ValidationStatus | None
    review_required: bool


class EvaluationReport(BaseModel):
    invoice_fields: dict[str, AccuracyScore]
    validation_status: AccuracyScore
    review_routing: AccuracyScore


def evaluate_cases(
    cases: list[EvaluationCase],
    outcomes: list[EvaluationOutcome],
) -> EvaluationReport:
    """Compare invoice ground truth with supplied outputs; never call an LLM."""
    case_ids = [case.case_id for case in cases]
    outcome_ids = [outcome.case_id for outcome in outcomes]

    if len(set(case_ids)) != len(case_ids):
        raise ValueError("Evaluation case IDs must be unique.")
    if len(set(outcome_ids)) != len(outcome_ids):
        raise ValueError("Evaluation outcome IDs must be unique.")
    if set(case_ids) != set(outcome_ids):
        raise ValueError("Evaluation cases and outcomes must have matching IDs.")

    outcomes_by_id = {outcome.case_id: outcome for outcome in outcomes}

    return EvaluationReport(
        invoice_fields=field_accuracy(
            [case.expected_invoice for case in cases],
            [outcomes_by_id[case.case_id].invoice for case in cases],
        ),
        validation_status=accuracy_score(
            sum(
                outcomes_by_id[case.case_id].validation_status
                == case.expected_validation_status
                for case in cases
            ),
            len(cases),
        ),
        review_routing=accuracy_score(
            sum(
                outcomes_by_id[case.case_id].review_required
                == case.expected_review_required
                for case in cases
            ),
            len(cases),
        ),
    )

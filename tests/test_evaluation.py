import pytest

from docuflow.evaluation.dataset import build_evaluation_dataset
from docuflow.evaluation.evaluate import EvaluationOutcome, evaluate_cases
from docuflow.validation.invoice_validator import validate_invoice
from docuflow.validation.purchase_order_matcher import match_purchase_order


def outcomes_from_ground_truth(cases):
    return [
        EvaluationOutcome(
            case_id=case.case_id,
            invoice=case.expected_invoice.model_copy(deep=True),
            purchase_order=case.expected_purchase_order.model_copy(deep=True),
            validation_status=case.expected_validation_status,
            match_status=case.expected_match_status,
            review_required=case.expected_review_required,
        )
        for case in cases
    ]


def test_synthetic_dataset_is_reproducible_and_covers_required_routing():
    cases = build_evaluation_dataset()

    assert cases == build_evaluation_dataset()
    assert {case.expected_match_status.value for case in cases} == {
        "matched",
        "mismatch",
        "needs_review",
    }
    assert {case.expected_validation_status.value for case in cases} == {
        "valid",
        "invalid",
    }
    assert any(case.expected_review_required for case in cases)
    assert all("EVAL-" in case.invoice_text for case in cases)


def test_synthetic_ground_truth_matches_deterministic_business_logic():
    for case in build_evaluation_dataset():
        assert (
            validate_invoice(case.expected_invoice).status
            == case.expected_validation_status
        )
        assert (
            match_purchase_order(
                case.expected_invoice,
                case.expected_purchase_order,
            ).status
            == case.expected_match_status
        )


def test_evaluation_reports_separate_per_field_and_workflow_metrics():
    cases = build_evaluation_dataset()
    report = evaluate_cases(cases, outcomes_from_ground_truth(cases))

    assert report.invoice_fields["invoice_number"].accuracy == 1
    assert report.purchase_order_fields["po_number"].accuracy == 1
    assert report.validation_status.accuracy == 1
    assert report.matching_status.accuracy == 1
    assert report.review_routing.accuracy == 1


def test_missing_extraction_prediction_counts_as_incorrect():
    cases = build_evaluation_dataset()
    outcomes = outcomes_from_ground_truth(cases)
    outcomes[0] = outcomes[0].model_copy(update={"invoice": None})

    report = evaluate_cases(cases, outcomes)

    assert report.invoice_fields["invoice_number"].correct == len(cases) - 1
    assert report.invoice_fields["invoice_number"].total == len(cases)


def test_extra_predicted_line_fields_count_as_incorrect():
    cases = build_evaluation_dataset()
    outcomes = outcomes_from_ground_truth(cases)
    invoice = outcomes[0].invoice.model_copy(deep=True)
    invoice.line_items.append(invoice.line_items[0].model_copy(deep=True))
    outcomes[0] = outcomes[0].model_copy(update={"invoice": invoice})

    report = evaluate_cases(cases, outcomes)

    assert report.invoice_fields["line_items[1].sku"].correct == 0
    assert report.invoice_fields["line_items[1].sku"].total == 1


def test_field_errors_do_not_change_validation_or_matching_scores():
    cases = build_evaluation_dataset()
    outcomes = outcomes_from_ground_truth(cases)
    wrong_po = outcomes[0].purchase_order.model_copy(update={"po_number": "WRONG-PO"})
    outcomes[0] = outcomes[0].model_copy(update={"purchase_order": wrong_po})

    report = evaluate_cases(cases, outcomes)

    assert report.purchase_order_fields["po_number"].accuracy < 1
    assert report.validation_status.accuracy == 1
    assert report.matching_status.accuracy == 1


def test_evaluation_rejects_missing_or_extra_outcome_ids():
    cases = build_evaluation_dataset()
    outcomes = outcomes_from_ground_truth(cases)[:-1]

    with pytest.raises(ValueError, match="matching IDs"):
        evaluate_cases(cases, outcomes)

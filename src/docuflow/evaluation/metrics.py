from collections import defaultdict
from typing import Any

from pydantic import BaseModel

_MISSING = object()


class AccuracyScore(BaseModel):
    correct: int
    total: int
    accuracy: float | None


def accuracy_score(correct: int, total: int) -> AccuracyScore:
    return AccuracyScore(
        correct=correct,
        total=total,
        accuracy=correct / total if total else None,
    )


def flatten_fields(value: Any, prefix: str = "") -> dict[str, Any]:
    """Flatten model data while retaining field paths for per-field scores."""
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="python")

    if isinstance(value, dict) and value:
        flattened: dict[str, Any] = {}
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else key
            flattened.update(flatten_fields(child, path))
        return flattened

    if isinstance(value, list) and value:
        flattened = {}
        for index, child in enumerate(value):
            path = f"{prefix}[{index}]"
            flattened.update(flatten_fields(child, path))
        return flattened

    return {prefix: value} if prefix else {}


def field_accuracy(
    expected_values: list[Any],
    predicted_values: list[Any],
) -> dict[str, AccuracyScore]:
    if len(expected_values) != len(predicted_values):
        raise ValueError(
            "Expected and predicted field collections must have equal lengths."
        )

    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])

    for expected, predicted in zip(expected_values, predicted_values):
        expected_fields = flatten_fields(expected)
        predicted_fields = flatten_fields(predicted) if predicted is not None else {}

        for field_name in expected_fields.keys() | predicted_fields.keys():
            counts = totals[field_name]
            counts[1] += 1
            expected_value = expected_fields.get(field_name, _MISSING)
            predicted_value = predicted_fields.get(field_name, _MISSING)
            if expected_value is not _MISSING and expected_value == predicted_value:
                counts[0] += 1

    return {
        field_name: accuracy_score(correct, total)
        for field_name, (correct, total) in sorted(totals.items())
    }

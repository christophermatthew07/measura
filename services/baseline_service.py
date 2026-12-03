from datetime import datetime
import math

from core.c_interface import (
    calculate_mean,
    calculate_sample_standard_deviation,
)


class BaselineSelectionError(ValueError):
    """Raised when the selected reference interval is invalid."""


def _parse_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        raise BaselineSelectionError("Missing or invalid timestamp.")

    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise BaselineSelectionError(
            f"Invalid timestamp: {value!r}"
        ) from exc


def _validate_reference_records(records, start_index, end_index):
    selected = records[start_index:end_index]

    if len(selected) < 2:
        raise BaselineSelectionError(
            "A reference interval needs at least two measurements."
        )

    values = []
    timestamps = []

    for offset, record in enumerate(selected):
        absolute_index = start_index + offset

        if not isinstance(record, dict):
            raise BaselineSelectionError(
                f"Invalid record at index {absolute_index}."
            )

        issues = record.get("issues") or []
        if issues:
            raise BaselineSelectionError(
                f"Record at index {absolute_index} has data-quality issues: "
                f"{issues}"
            )

        value = record.get("value")

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise BaselineSelectionError(
                f"Invalid measurement value at index {absolute_index}."
            )

        value = float(value)

        if not math.isfinite(value):
            raise BaselineSelectionError(
                f"Non-finite measurement at index {absolute_index}."
            )

        timestamp = _parse_timestamp(record.get("timestamp"))

        if timestamps:
            try:
                is_increasing = timestamp > timestamps[-1]
            except TypeError as exc:
                raise BaselineSelectionError(
                    "Timestamps must use a consistent timezone format."
                ) from exc

            if not is_increasing:
                raise BaselineSelectionError(
                    "Reference timestamps must be strictly increasing."
                )

        values.append(value)
        timestamps.append(timestamp)

    return selected, values, timestamps


def build_baseline(analysis_result, start_index, end_index):
    """
    Build a reference baseline from a user-selected, known-normal interval.

    start_index: inclusive measurement index
    end_index: exclusive measurement index
    """

    if not isinstance(analysis_result, dict):
        raise BaselineSelectionError("Invalid analysis result.")

    records = analysis_result.get("measurements")

    if not isinstance(records, list):
        raise BaselineSelectionError(
            "Analysis result does not contain a measurements list."
        )

    if (
        isinstance(start_index, bool)
        or isinstance(end_index, bool)
        or not isinstance(start_index, int)
        or not isinstance(end_index, int)
    ):
        raise BaselineSelectionError("Baseline indices must be integers.")

    if start_index < 0 or end_index > len(records):
        raise BaselineSelectionError("Baseline indices are out of range.")

    if end_index <= start_index:
        raise BaselineSelectionError(
            "Baseline end index must be greater than start index."
        )

    selected, values, timestamps = _validate_reference_records(
        records,
        start_index,
        end_index,
    )

    mean = calculate_mean(values)
    standard_deviation = calculate_sample_standard_deviation(values)

    return {
        "method": "user_selected_reference_interval",
        "start_index": start_index,
        "end_index": end_index,
        "start_row": selected[0].get("row_number"),
        "end_row": selected[-1].get("row_number"),
        "start_timestamp": timestamps[0].isoformat(),
        "end_timestamp": timestamps[-1].isoformat(),
        "sample_count": len(values),
        "mean": mean,
        "standard_deviation": standard_deviation,
    }
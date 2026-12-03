
"""
Measura - Measurement Analysis Service

Coordinates CSV import, data validation, and numerical
computation to produce a structured measurement analysis.
"""

from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Any

from config import DEFAULT_TIMESTAMP_FORMAT

from services.csv_service import load_measurement_csv
from services.validation_service import validate_measurement_records

from core.c_interface import (
    calculate_mean,
    calculate_min_max,
    calculate_sample_standard_deviation,
    calculate_max_abs_rate_of_change,
    validate_thresholds,
    classify_measurement,
)


ALLOWED_THRESHOLD_KEYS = {
    "lower_warning",
    "upper_warning",
    "lower_critical",
    "upper_critical",
}


# ==========================================
# 1. EXTRACT VALID NUMERICAL MEASUREMENTS
# ==========================================

def _extract_valid_values(
    parsed_records: list[dict[str, Any]],
) -> list[float]:
    """
    Return all finite numerical measurements.

    Records with invalid or missing values are excluded
    from numerical calculations but remain in the
    original analysis result.
    """

    return [
        record["value"]
        for record in parsed_records
        if record["value"] is not None
    ]


# ==========================================
# 2. CALCULATE DESCRIPTIVE STATISTICS
# ==========================================

def _calculate_statistics(
    values: list[float],
) -> dict[str, Any]:
    """
    Calculate descriptive statistics.

    Numerical computation is delegated to the C engine
    wherever a corresponding C function exists.
    """

    if not values:
        return {
            "valid_numeric_samples": 0,
            "mean": None,
            "median": None,
            "minimum": None,
            "maximum": None,
            "range": None,
            "sample_standard_deviation": None,
        }

    # C: Mean
    mean_value = calculate_mean(values)

    # C: Minimum and maximum
    minimum, maximum = calculate_min_max(values)

    # Python: Median
    median_value = median(values)

    # Python: Range
    measurement_range = maximum - minimum

    # C: Sample standard deviation
    standard_deviation = None

    if len(values) >= 2:
        standard_deviation = (
            calculate_sample_standard_deviation(values)
        )

    return {
        "valid_numeric_samples": len(values),
        "mean": mean_value,
        "median": median_value,
        "minimum": minimum,
        "maximum": maximum,
        "range": measurement_range,
        "sample_standard_deviation": standard_deviation,
    }


# ==========================================
# 3. CHECK RATE-OF-CHANGE ELIGIBILITY
# ==========================================

def _calculate_rate_of_change(
    parsed_records: list[dict[str, Any]],
) -> tuple[float | None, str | None]:
    """
    Calculate maximum absolute rate of change.

    Rate calculation requires:
    - At least two records.
    - A valid numerical value in every record.
    - A valid timestamp in every record.
    - Strictly increasing timestamps.

    Irregular positive sampling intervals are allowed
    because actual elapsed time is used.
    """

    if len(parsed_records) < 2:
        return None, "At least two records are required."

    values = []
    timestamps = []

    for record in parsed_records:

        value = record["value"]
        timestamp = record["timestamp"]

        if value is None:
            return (
                None,
                "Rate calculation requires valid values in every record.",
            )

        if timestamp is None:
            return (
                None,
                "Rate calculation requires valid timestamps in every record.",
            )

        values.append(value)
        timestamps.append(timestamp)

    # Verify strict chronological order.
    for previous, current in zip(
        timestamps,
        timestamps[1:],
    ):

        if current <= previous:
            return (
                None,
                "Timestamps must be strictly increasing.",
            )

    # Use relative seconds rather than absolute timestamps.
    # This avoids unnecessary large numeric values.
    first_timestamp = timestamps[0]

    timestamps_seconds = [
        (timestamp - first_timestamp).total_seconds()
        for timestamp in timestamps
    ]

    result = calculate_max_abs_rate_of_change(
        values,
        timestamps_seconds,
    )

    return result, None


# ==========================================
# 4. OPTIONAL THRESHOLD CLASSIFICATION
# ==========================================

def _evaluate_thresholds(
    parsed_records: list[dict[str, Any]],
    thresholds: dict[str, float | None],
) -> list[dict[str, Any]]:
    """
    Classify every valid numerical measurement.

    Invalid numerical observations are preserved in
    the records but are not classified.
    """

    unknown_keys = set(thresholds) - ALLOWED_THRESHOLD_KEYS

    if unknown_keys:
        raise ValueError(
            f"Unsupported threshold keys: {sorted(unknown_keys)}"
        )

    # Validate configuration once before classification.
    validate_thresholds(**thresholds)

    classifications = []

    for record in parsed_records:

        value = record["value"]

        if value is None:
            continue

        severity = classify_measurement(
            value,
            **thresholds,
        )

        classifications.append({
            "row_number": record["row_number"],
            "value": value,
            "severity": severity,
        })

    return classifications


# ==========================================
# 5. MAIN ANALYSIS FUNCTION
# ==========================================

def analyze_measurement_records(
    records: list[dict[str, str | None]],
    *,
    timestamp_format: str = DEFAULT_TIMESTAMP_FORMAT,
    thresholds: dict[str, float | None] | None = None,
) -> dict[str, Any]:
    """
    Validate and analyze imported measurement records.

    Returns:
        Structured analysis results containing:
        - Descriptive statistics
        - Rate of change
        - Data quality information
        - Optional threshold classifications
        - Original and parsed measurement records
    """

    if not records:
        raise ValueError(
            "Cannot analyze an empty measurement dataset."
        )

    # Step 1: Validate input data.
    validation = validate_measurement_records(
        records,
        timestamp_format=timestamp_format,
    )

    parsed_records = validation["parsed_records"]

    # Step 2: Extract usable numerical values.
    values = _extract_valid_values(parsed_records)

    # Step 3: Calculate descriptive statistics.
    statistics = _calculate_statistics(values)

    # Step 4: Calculate rate of change if eligible.
    rate, rate_reason = _calculate_rate_of_change(
        parsed_records
    )

    statistics["maximum_absolute_rate_of_change"] = rate

    # Step 5: Evaluate optional thresholds.
    classifications = None

    if thresholds is not None:
        classifications = _evaluate_thresholds(
            parsed_records,
            thresholds,
        )

    # Step 6: Prepare JSON-friendly measurement records.
    output_records = []

    for record in parsed_records:

        timestamp = record["timestamp"]

        output_records.append({
            "row_number": record["row_number"],
            "raw_timestamp": record["raw_timestamp"],
            "raw_value": record["raw_value"],
            "timestamp": (
                timestamp.isoformat()
                if timestamp is not None
                else None
            ),
            "value": record["value"],
            "issues": record["issues"],
        })

    # Step 7: Build final analysis result.
    return {
        "total_samples": len(parsed_records),

        "statistics": statistics,

        "rate_of_change": {
            "available": rate is not None,
            "value": rate,
            "unavailable_reason": rate_reason,
        },

        "data_quality": {
            "is_valid": validation["is_valid"],
            "total_rows": validation["total_rows"],
            "rows_with_issues": validation["rows_with_issues"],
            "summary": validation["summary"],
            "issues": validation["issues"],
        },

        "measurements": output_records,

        "threshold_classifications": classifications,
    }


# ==========================================
# 6. ANALYZE DIRECTLY FROM A CSV FILE
# ==========================================

def analyze_measurement_csv(
    file_path: str | Path,
    *,
    timestamp_format: str = DEFAULT_TIMESTAMP_FORMAT,
    thresholds: dict[str, float | None] | None = None,
) -> dict[str, Any]:
    """
    Complete workflow:
    CSV import -> validation -> numerical analysis.
    """

    records = load_measurement_csv(file_path)

    return analyze_measurement_records(
        records,
        timestamp_format=timestamp_format,
        thresholds=thresholds,
    )

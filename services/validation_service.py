
"""
Measura - Data Validation Service

Checks measurement records for missing values,
invalid timestamps, invalid numbers, and time-related
data quality problems.

Original input records are never modified or discarded.
"""

import math

from datetime import datetime
from statistics import median
from typing import Any

from config import DEFAULT_TIMESTAMP_FORMAT


def validate_measurement_records(
    records: list[dict[str, str | None]],
    timestamp_format: str = DEFAULT_TIMESTAMP_FORMAT,
) -> dict[str, Any]:
    """
    Validate imported measurement records.

    Returns:
        A dictionary containing:
        - parsed records
        - detected issues
        - data quality summary
        - expected sampling interval
        - overall validation status
    """

    parsed_records = []
    issues = []

    previous_timestamp = None
    intervals = []

    # ==========================================
    # 1. PARSE TIMESTAMPS AND NUMERICAL VALUES
    # ==========================================

    for index, record in enumerate(records):

        row_number = index + 2  # CSV header occupies row 1

        raw_timestamp = record.get("timestamp")
        raw_value = record.get("value")

        timestamp = None
        value = None
        record_issues = []

        parsed_record = {
            "row_number": row_number,
            "raw_timestamp": raw_timestamp,
            "raw_value": raw_value,
            "timestamp": None,
            "value": None,
            "sampling_interval_seconds": None,
            "issues": record_issues,
        }

        def add_issue(code: str, message: str) -> None:
            """Attach a data quality issue to this record."""

            issue = {
                "row_number": row_number,
                "code": code,
                "message": message,
            }

            record_issues.append(code)
            issues.append(issue)

        # ======================================
        # 2. VALIDATE TIMESTAMP
        # ======================================

        if raw_timestamp is None or not str(raw_timestamp).strip():

            add_issue(
                "missing_timestamp",
                "Timestamp is missing.",
            )

        else:

            try:
                timestamp = datetime.strptime(
                    str(raw_timestamp).strip(),
                    timestamp_format,
                )

                parsed_record["timestamp"] = timestamp

            except ValueError:

                add_issue(
                    "invalid_timestamp",
                    "Timestamp does not match the expected format.",
                )

        # ======================================
        # 3. VALIDATE NUMERICAL VALUE
        # ======================================

        if raw_value is None or not str(raw_value).strip():

            add_issue(
                "missing_value",
                "Measurement value is missing.",
            )

        else:

            try:
                value = float(str(raw_value).strip())

                if not math.isfinite(value):

                    value = None

                    add_issue(
                        "non_finite_value",
                        "Measurement must be a finite number.",
                    )

                else:
                    parsed_record["value"] = value

            except ValueError:

                add_issue(
                    "non_numeric_value",
                    "Measurement value is not numerical.",
                )

        # ======================================
        # 4. CHECK TIMESTAMP ORDER AND DUPLICATES
        # ======================================

        if timestamp is not None:

            if previous_timestamp is not None:

                interval = (
                    timestamp - previous_timestamp
                ).total_seconds()

                parsed_record["sampling_interval_seconds"] = interval

                if interval == 0:

                    add_issue(
                        "duplicate_timestamp",
                        "Timestamp duplicates an earlier observation.",
                    )

                elif interval < 0:

                    add_issue(
                        "non_monotonic_timestamp",
                        "Timestamp is earlier than the previous valid timestamp.",
                    )

                else:

                    intervals.append((index, interval))

            previous_timestamp = timestamp

        parsed_records.append(parsed_record)

    # ==========================================
    # 5. DETECT IRREGULAR SAMPLING INTERVALS
    # ==========================================

    expected_interval = None

    # At least two positive intervals are needed
    # before comparing sampling consistency.

    if len(intervals) >= 2:

        interval_values = [
            interval for _, interval in intervals
        ]

        expected_interval = median(interval_values)

        for record_index, interval in intervals:

            if not math.isclose(
                interval,
                expected_interval,
                rel_tol=0.0,
                abs_tol=1e-9,
            ):

                parsed_records[record_index]["issues"].append(
                    "irregular_sampling_interval"
                )

                issues.append({
                    "row_number": parsed_records[record_index]["row_number"],
                    "code": "irregular_sampling_interval",
                    "message": (
                        f"Sampling interval is {interval} seconds; "
                        f"expected median is {expected_interval} seconds."
                    ),
                })

    # ==========================================
    # 6. BUILD DATA QUALITY SUMMARY
    # ==========================================

    issue_codes = [
        "missing_timestamp",
        "invalid_timestamp",
        "missing_value",
        "non_numeric_value",
        "non_finite_value",
        "duplicate_timestamp",
        "non_monotonic_timestamp",
        "irregular_sampling_interval",
    ]

    summary = {
        code: sum(
            1 for issue in issues
            if issue["code"] == code
        )
        for code in issue_codes
    }

    rows_with_issues = sum(
        1 for record in parsed_records
        if record["issues"]
    )

    return {
        "total_rows": len(parsed_records),
        "rows_with_issues": rows_with_issues,
        "parsed_records": parsed_records,
        "issues": issues,
        "summary": summary,
        "expected_sampling_interval_seconds": expected_interval,
        "is_valid": len(issues) == 0,
    }


"""
Tests for Measura Data Validation Service.
"""

from pathlib import Path

import pytest

from services.csv_service import load_measurement_csv
from services.validation_service import validate_measurement_records


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_and_validate(filename):
    """Load a sample CSV and validate its records."""

    file_path = PROJECT_ROOT / "sample_data" / filename
    records = load_measurement_csv(file_path)

    return validate_measurement_records(records)


# ==========================================
# 1. VALID MEASUREMENT DATA
# ==========================================

def test_valid_temperature_data():
    result = load_and_validate("valid/temperature.csv")

    assert result["is_valid"] is True
    assert result["total_rows"] == 5
    assert result["rows_with_issues"] == 0
    assert result["issues"] == []


# ==========================================
# 2. PROBLEMATIC MEASUREMENT DATA
# ==========================================

@pytest.mark.parametrize(
    "filename, expected_issue",
    [
        ("invalid/missing_value.csv", "missing_value"),
        ("invalid/non_numeric_value.csv", "non_numeric_value"),
        ("invalid/invalid_timestamp.csv", "invalid_timestamp"),
        ("invalid/duplicate_timestamp.csv", "duplicate_timestamp"),
        ("invalid/non_monotonic_timestamp.csv", "non_monotonic_timestamp"),
        ("invalid/irregular_sampling.csv", "irregular_sampling_interval"),
    ],
)
def test_detects_data_quality_issues(filename, expected_issue):
    result = load_and_validate(filename)

    assert result["is_valid"] is False
    assert result["summary"][expected_issue] >= 1


# ==========================================
# 3. MISSING TIMESTAMP
# ==========================================

def test_detects_missing_timestamp(tmp_path):
    file_path = tmp_path / "missing_timestamp.csv"

    file_path.write_text(
        "timestamp,value\n"
        ",24.5\n",
        encoding="utf-8",
    )

    records = load_measurement_csv(file_path)
    result = validate_measurement_records(records)

    assert result["summary"]["missing_timestamp"] == 1
    assert result["is_valid"] is False


# ==========================================
# 4. NON-FINITE NUMERICAL VALUES
# ==========================================

@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_rejects_non_finite_values(tmp_path, value):
    file_path = tmp_path / "non_finite.csv"

    file_path.write_text(
        f"timestamp,value\n"
        f"2026-12-02 10:00:00,{value}\n",
        encoding="utf-8",
    )

    records = load_measurement_csv(file_path)
    result = validate_measurement_records(records)

    assert result["summary"]["non_finite_value"] == 1
    assert result["parsed_records"][0]["value"] is None


# ==========================================
# 5. ORIGINAL DATA PRESERVATION
# ==========================================

def test_original_records_remain_unchanged():
    records = load_measurement_csv(
        PROJECT_ROOT / "sample_data" / "invalid" / "missing_value.csv"
    )

    original_records = [record.copy() for record in records]

    validate_measurement_records(records)

    assert records == original_records

    # The missing measurement must remain in the dataset.
    assert records[1]["value"] == ""

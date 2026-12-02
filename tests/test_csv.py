
"""
Tests for Measura CSV Import Service.
"""

from pathlib import Path

import pytest

from services.csv_service import (
    CSVImportError,
    load_measurement_csv,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


# ==========================================
# 1. VALID CSV FILES
# ==========================================

@pytest.mark.parametrize(
    "filename, expected_value",
    [
        ("temperature.csv", "24.5"),
        ("humidity.csv", "45.0"),
        ("voltage.csv", "12.00"),
    ],
)
def test_load_valid_measurement_csv(filename, expected_value):
    file_path = PROJECT_ROOT / "sample_data" / "valid" / filename

    records = load_measurement_csv(file_path)

    assert len(records) == 5
    assert records[0]["timestamp"] == "2026-12-02 10:00:00"
    assert records[0]["value"] == expected_value


# ==========================================
# 2. PRESERVE INVALID MEASUREMENTS
# ==========================================

def test_missing_values_are_preserved():
    file_path = (
        PROJECT_ROOT
        / "sample_data"
        / "invalid"
        / "missing_value.csv"
    )

    records = load_measurement_csv(file_path)

    assert len(records) == 3
    assert records[1]["value"] == ""


def test_non_numeric_values_are_preserved():
    file_path = (
        PROJECT_ROOT
        / "sample_data"
        / "invalid"
        / "non_numeric_value.csv"
    )

    records = load_measurement_csv(file_path)

    assert records[1]["value"] == "invalid"


# ==========================================
# 3. FILE VALIDATION
# ==========================================

def test_rejects_non_csv_file(tmp_path):
    file_path = tmp_path / "measurement.txt"
    file_path.write_text("test data")

    with pytest.raises(CSVImportError):
        load_measurement_csv(file_path)


def test_rejects_missing_file(tmp_path):
    file_path = tmp_path / "missing.csv"

    with pytest.raises(CSVImportError):
        load_measurement_csv(file_path)


# ==========================================
# 4. CSV STRUCTURE VALIDATION
# ==========================================

def test_rejects_invalid_header(tmp_path):
    file_path = tmp_path / "invalid_header.csv"

    file_path.write_text(
        "time,measurement\n"
        "2026-12-02 10:00:00,24.5\n",
        encoding="utf-8",
    )

    with pytest.raises(CSVImportError):
        load_measurement_csv(file_path)


def test_rejects_duplicate_columns(tmp_path):
    file_path = tmp_path / "duplicate_columns.csv"

    file_path.write_text(
        "timestamp,value,value\n"
        "2026-12-02 10:00:00,24.5,25.0\n",
        encoding="utf-8",
    )

    with pytest.raises(CSVImportError):
        load_measurement_csv(file_path)


def test_rejects_extra_columns_in_data(tmp_path):
    file_path = tmp_path / "extra_columns.csv"

    file_path.write_text(
        "timestamp,value\n"
        "2026-12-02 10:00:00,24.5,extra\n",
        encoding="utf-8",
    )

    with pytest.raises(CSVImportError):
        load_measurement_csv(file_path)

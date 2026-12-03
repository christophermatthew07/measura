
from pathlib import Path

import pytest

from services.analysis_service import (
    analyze_measurement_csv,
    analyze_measurement_records,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def sample_path(name):
    return PROJECT_ROOT / "sample_data" / name


def test_analyze_valid_temperature_csv():
    result = analyze_measurement_csv(
        sample_path("valid/temperature.csv")
    )

    assert result["total_samples"] == 5
    assert result["statistics"]["valid_numeric_samples"] == 5
    assert result["data_quality"]["is_valid"] is True


def test_calculate_temperature_statistics():
    result = analyze_measurement_csv(
        sample_path("valid/temperature.csv")
    )

    stats = result["statistics"]

    assert stats["minimum"] == pytest.approx(24.5)
    assert stats["maximum"] == pytest.approx(25.1)
    assert stats["range"] == pytest.approx(0.6)
    assert stats["mean"] == pytest.approx(24.82)
    assert stats["median"] == pytest.approx(24.8)


def test_calculate_rate_with_actual_timestamps():
    result = analyze_measurement_csv(
        sample_path("valid/temperature.csv")
    )

    rate = result["rate_of_change"]

    assert rate["available"] is True
    assert rate["value"] == pytest.approx(0.4)


def test_missing_measurement_does_not_remove_record():
    result = analyze_measurement_csv(
        sample_path("invalid/missing_value.csv")
    )

    assert result["total_samples"] == 3
    assert result["statistics"]["valid_numeric_samples"] == 2

    assert result["data_quality"]["summary"]["missing_value"] == 1

    assert result["measurements"][1]["raw_value"] == ""


def test_rate_unavailable_when_measurement_is_missing():
    result = analyze_measurement_csv(
        sample_path("invalid/missing_value.csv")
    )

    assert result["rate_of_change"]["available"] is False
    assert result["rate_of_change"]["value"] is None


def test_rate_unavailable_for_duplicate_timestamps():
    result = analyze_measurement_csv(
        sample_path("invalid/duplicate_timestamp.csv")
    )

    assert result["rate_of_change"]["available"] is False


def test_irregular_sampling_can_still_produce_rate():
    result = analyze_measurement_csv(
        sample_path("invalid/irregular_sampling.csv")
    )

    assert result["rate_of_change"]["available"] is True
    assert result["data_quality"]["is_valid"] is False


def test_threshold_classification():
    records = [
        {"timestamp": "2026-12-02 10:00:00", "value": "12.0"},
        {"timestamp": "2026-12-02 10:00:01", "value": "13.0"},
        {"timestamp": "2026-12-02 10:00:02", "value": "15.0"},
    ]

    thresholds = {
        "lower_warning": 11.0,
        "upper_warning": 13.0,
        "lower_critical": 10.0,
        "upper_critical": 15.0,
    }

    result = analyze_measurement_records(
        records,
        thresholds=thresholds,
    )

    classifications = result["threshold_classifications"]

    assert [item["severity"] for item in classifications] == [
        "normal",
        "warning",
        "critical",
    ]


def test_empty_dataset_is_rejected():
    with pytest.raises(ValueError):
        analyze_measurement_records([])

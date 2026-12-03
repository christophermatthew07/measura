import pytest

from services.baseline_service import build_baseline
from services.anomaly_service import (
    detect_anomalies,
    _holm_adjust,
)


REFERENCE = [-1.0, -0.5, 0.0, 0.5, 1.0] * 6


def make_analysis(values, issues=None):
    issues = issues or [[] for _ in values]

    measurements = []

    for index, value in enumerate(values):
        measurements.append({
            "row_number": index + 1,
            "timestamp": f"2026-01-01T00:{index // 60:02d}:{index % 60:02d}",
            "value": value,
            "issues": issues[index],
        })

    return {"measurements": measurements}


def run_detection(current_values, alpha=0.05):
    all_values = REFERENCE + current_values
    analysis = make_analysis(all_values)

    baseline = build_baseline(
        analysis,
        0,
        len(REFERENCE),
    )

    result = detect_anomalies(
        analysis,
        baseline,
        window_size=len(current_values),
        alpha=alpha,
        measurement_type="temperature",
    )

    return result["evaluations"][0]


def test_normal_measurements_are_classified_as_normal():
    current = [value + 0.05 for value in REFERENCE]

    result = run_detection(current)

    assert result["status"] == "normal"
    assert result["mean_change_detected"] is False
    assert result["variability_change_detected"] is False


def test_mean_change_alone_is_warning():
    current = [value + 3.0 for value in REFERENCE]

    result = run_detection(current)

    assert result["status"] == "warning"
    assert result["mean_change_detected"] is True
    assert result["variability_change_detected"] is False


def test_variability_increase_alone_is_warning():
    current = [value * 4.0 + 0.05 for value in REFERENCE]

    result = run_detection(current)

    assert result["status"] == "warning"
    assert result["mean_change_detected"] is False
    assert result["variability_change_detected"] is True
    assert result["variability_direction"] == "increase"


def test_mean_change_and_variability_increase_are_critical():
    current = [value * 4.0 + 3.0 for value in REFERENCE]

    result = run_detection(current)

    assert result["status"] == "critical"
    assert result["mean_change_detected"] is True
    assert result["variability_change_detected"] is True
    assert result["variability_direction"] == "increase"


def test_significant_variability_decrease_is_warning():
    current = [value * 0.1 + 0.05 for value in REFERENCE]

    result = run_detection(current)

    assert result["status"] == "warning"
    assert result["variability_change_detected"] is True
    assert result["variability_direction"] == "decrease"


def test_result_is_independent_of_measurement_unit_scale():
    current = [value * 4.0 + 3.0 for value in REFERENCE]

    original = run_detection(current)

    scale_factor = 100.0
    scaled_reference = [value * scale_factor for value in REFERENCE]
    scaled_current = [value * scale_factor for value in current]

    analysis = make_analysis(scaled_reference + scaled_current)

    baseline = build_baseline(
        analysis,
        0,
        len(scaled_reference),
    )

    scaled_result = detect_anomalies(
        analysis,
        baseline,
        window_size=len(scaled_current),
        alpha=0.05,
        measurement_type="voltage",
    )["evaluations"][0]

    assert original["status"] == scaled_result["status"]
    assert original["mean_change_detected"] == (
        scaled_result["mean_change_detected"]
    )
    assert original["variability_change_detected"] == (
        scaled_result["variability_change_detected"]
    )


def test_window_with_data_quality_issue_is_skipped():
    values = REFERENCE + REFERENCE
    issues = [[] for _ in values]
    issues[len(REFERENCE) + 2] = ["missing_value"]

    analysis = make_analysis(values, issues)

    baseline = build_baseline(
        analysis,
        0,
        len(REFERENCE),
    )

    result = detect_anomalies(
        analysis,
        baseline,
        window_size=len(REFERENCE),
        alpha=0.05,
    )

    assert result["evaluations"][0]["status"] == "skipped"
    assert result["evaluations"][0]["reason"] == "data_quality_issue"


def test_incomplete_final_window_is_skipped():
    values = REFERENCE + [1.0, 2.0, 3.0]

    analysis = make_analysis(values)

    baseline = build_baseline(
        analysis,
        0,
        len(REFERENCE),
    )

    result = detect_anomalies(
        analysis,
        baseline,
        window_size=10,
        alpha=0.05,
    )

    assert result["evaluations"][0]["status"] == "skipped"
    assert result["evaluations"][0]["reason"] == "incomplete_window"


def test_holm_adjustment_controls_multiple_tests():
    adjusted = _holm_adjust([0.01, 0.04, 0.03])

    assert adjusted == pytest.approx([0.03, 0.06, 0.06])


def test_rejects_invalid_alpha():
    values = REFERENCE + REFERENCE
    analysis = make_analysis(values)

    baseline = build_baseline(
        analysis,
        0,
        len(REFERENCE),
    )

    with pytest.raises(ValueError):
        detect_anomalies(
            analysis,
            baseline,
            window_size=len(REFERENCE),
            alpha=1.0,
        )
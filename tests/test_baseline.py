import pytest

from services.baseline_service import (
    BaselineSelectionError,
    build_baseline,
)


def make_analysis(values, issues=None):
    issues = issues or [[] for _ in values]

    measurements = []

    for index, value in enumerate(values):
        measurements.append({
            "row_number": index + 1,
            "timestamp": f"2026-01-01T00:00:{index:02d}",
            "value": value,
            "issues": issues[index],
        })

    return {"measurements": measurements}


def test_builds_baseline_from_selected_interval():
    result = make_analysis([99.0, 1.0, 2.0, 3.0, 99.0])

    baseline = build_baseline(result, 1, 4)

    assert baseline["start_index"] == 1
    assert baseline["end_index"] == 4
    assert baseline["sample_count"] == 3
    assert baseline["mean"] == pytest.approx(2.0)
    assert baseline["standard_deviation"] == pytest.approx(1.0)


def test_rejects_baseline_with_data_quality_issue():
    issues = [[], [], ["missing_value"], []]
    result = make_analysis([1.0, 2.0, 3.0, 4.0], issues)

    with pytest.raises(BaselineSelectionError):
        build_baseline(result, 0, 4)


def test_rejects_baseline_with_non_monotonic_timestamps():
    result = make_analysis([1.0, 2.0, 3.0])
    result["measurements"][2]["timestamp"] = (
        result["measurements"][0]["timestamp"]
    )

    with pytest.raises(BaselineSelectionError):
        build_baseline(result, 0, 3)


def test_rejects_baseline_with_invalid_value():
    result = make_analysis([1.0, None, 3.0])

    with pytest.raises(BaselineSelectionError):
        build_baseline(result, 0, 3)


def test_rejects_baseline_with_invalid_range():
    result = make_analysis([1.0, 2.0, 3.0])

    with pytest.raises(BaselineSelectionError):
        build_baseline(result, 0, 5)


def test_rejects_baseline_with_too_few_samples():
    result = make_analysis([1.0, 2.0, 3.0])

    with pytest.raises(BaselineSelectionError):
        build_baseline(result, 1, 2)
import pytest

from services.event_service import (
    EventInputError,
    group_anomaly_events,
)


def make_window(
    number,
    status,
    start,
    end,
    *,
    mean_change=False,
    variability_change=False,
    variability_direction=None,
    mean_difference=0.0,
    sd_ratio=1.0,
    mean_p=0.5,
    variability_p=0.5,
):
    return {
        "window_number": number,
        "status": status,
        "start_index": start,
        "end_index": end,
        "start_row": start + 1,
        "end_row": end,
        "start_timestamp": f"2026-01-01T00:00:{start:02d}",
        "end_timestamp": f"2026-01-01T00:00:{end:02d}",
        "sample_count": end - start,
        "mean_change_detected": mean_change,
        "variability_change_detected": variability_change,
        "variability_direction": variability_direction,
        "mean_difference": mean_difference,
        "standard_deviation_ratio": sd_ratio,
        "mean_p_value_adjusted": mean_p,
        "variability_p_value_adjusted": variability_p,
    }


def test_normal_windows_create_no_events():
    result = group_anomaly_events({
        "evaluations": [
            make_window(1, "normal", 0, 5)
        ]
    })

    assert result["events"] == []
    assert result["summary"]["normal_window_count"] == 1


def test_one_warning_window_creates_warning_event():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1,
                "warning",
                0,
                5,
                mean_change=True,
                mean_difference=2.4,
                mean_p=0.001,
            )
        ]
    })

    event = result["events"][0]

    assert event["severity"] == "warning"
    assert event["event_type"] == "mean_shift"
    assert event["window_count"] == 1
    assert event["conditions"] == ["mean_shift"]


def test_adjacent_warning_windows_are_grouped():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1, "warning", 0, 5,
                mean_change=True,
            ),
            make_window(
                2, "warning", 5, 10,
                mean_change=True,
            ),
        ]
    })

    assert len(result["events"]) == 1
    assert result["events"][0]["window_count"] == 2
    assert result["events"][0]["windows"] == [1, 2]


def test_event_severity_escalates_to_critical():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1, "warning", 0, 5,
                mean_change=True,
            ),
            make_window(
                2,
                "critical",
                5,
                10,
                mean_change=True,
                variability_change=True,
                variability_direction="increase",
            ),
        ]
    })

    assert len(result["events"]) == 1

    event = result["events"][0]

    assert event["severity"] == "critical"
    assert event["event_type"] == "combined_anomaly"

    assert set(event["conditions"]) == {
        "mean_shift",
        "variability_increase",
    }


def test_normal_window_closes_event_and_starts_new_event_later():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1, "warning", 0, 5,
                mean_change=True,
            ),
            make_window(2, "normal", 5, 10),
            make_window(
                3, "warning", 10, 15,
                mean_change=True,
            ),
        ]
    })

    assert len(result["events"]) == 2
    assert result["events"][0]["start_index"] == 0
    assert result["events"][1]["start_index"] == 10


def test_skipped_window_breaks_event_continuity():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1, "warning", 0, 5,
                mean_change=True,
            ),
            make_window(2, "skipped", 5, 10),
            make_window(
                3, "warning", 10, 15,
                mean_change=True,
            ),
        ]
    })

    assert len(result["events"]) == 2
    assert result["summary"]["skipped_window_count"] == 1


def test_index_gap_breaks_event_continuity():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1, "warning", 0, 5,
                mean_change=True,
            ),
            make_window(
                2, "critical", 6, 11,
                mean_change=True,
            ),
        ]
    })

    assert len(result["events"]) == 2


def test_variability_increase_alone_is_reported_correctly():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1,
                "warning",
                0,
                5,
                variability_change=True,
                variability_direction="increase",
            )
        ]
    })

    assert result["events"][0]["event_type"] == "variability_increase"


def test_variability_decrease_alone_is_not_mislabeled_as_increase():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1,
                "warning",
                0,
                5,
                variability_change=True,
                variability_direction="decrease",
            )
        ]
    })

    assert result["events"][0]["event_type"] == "variability_decrease"


def test_event_contains_duration_and_measurement_evidence():
    result = group_anomaly_events({
        "evaluations": [
            make_window(
                1,
                "warning",
                0,
                5,
                mean_change=True,
                mean_difference=-3.2,
                sd_ratio=1.4,
                mean_p=0.002,
            ),
            make_window(
                2,
                "warning",
                5,
                10,
                mean_change=True,
                mean_difference=-4.1,
                sd_ratio=1.5,
                mean_p=0.001,
            ),
        ]
    })

    event = result["events"][0]

    assert event["duration_seconds"] == 10.0

    assert (
        event["maximum_absolute_mean_difference"]
        == pytest.approx(4.1)
    )

    assert (
        event["maximum_standard_deviation_ratio"]
        == pytest.approx(1.5)
    )

    assert (
        event["strongest_evidence"]["smallest_adjusted_p_value"]
        == 0.001
    )


def test_invalid_status_is_rejected():
    with pytest.raises(EventInputError):
        group_anomaly_events({
            "evaluations": [
                make_window(1, "alarm", 0, 5)
            ]
        })


def test_missing_evaluations_is_rejected():
    with pytest.raises(EventInputError):
        group_anomaly_events({})


def test_p_values_can_be_used_when_explicit_detection_flags_are_absent():
    window = make_window(1, "warning", 0, 5)

    window.pop("mean_change_detected")
    window.pop("variability_change_detected")

    window["mean_p_value_adjusted"] = 0.001

    result = group_anomaly_events({
        "settings": {"alpha": 0.05},
        "evaluations": [window],
    })

    assert result["events"][0]["conditions"] == ["mean_shift"]


def test_zero_length_window_is_rejected():
    window = make_window(
        1, "warning", 5, 5,
        mean_change=True,
    )

    with pytest.raises(EventInputError):
        group_anomaly_events({
            "evaluations": [window]
        })
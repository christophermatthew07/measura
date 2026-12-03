import sys
import types

from services import anomaly_pipeline


def test_pipeline_builds_baseline_then_anomaly_then_events(monkeypatch):
    calls = []

    fake_baseline = {
        "start_index": 0,
        "end_index": 4,
    }

    fake_anomaly = {
        "evaluations": [],
    }

    fake_events = {
        "events": [],
        "summary": {
            "event_count": 0,
        },
    }

    baseline_module = types.ModuleType(
        "services.baseline_service"
    )

    anomaly_module = types.ModuleType(
        "services.anomaly_service"
    )

    event_module = types.ModuleType(
        "services.event_service"
    )

    def fake_build_baseline(
        analysis_result,
        start_index,
        end_index,
    ):
        calls.append((
            "baseline",
            analysis_result,
            start_index,
            end_index,
        ))

        return fake_baseline

    def fake_detect_anomalies(
        analysis_result,
        baseline,
        *,
        window_size,
        alpha,
        measurement_type=None,
    ):
        calls.append((
            "anomaly",
            analysis_result,
            baseline,
            window_size,
            alpha,
            measurement_type,
        ))

        return fake_anomaly

    def fake_group_events(anomaly_result):
        calls.append((
            "events",
            anomaly_result,
        ))

        return fake_events

    baseline_module.build_baseline = fake_build_baseline
    anomaly_module.detect_anomalies = fake_detect_anomalies
    event_module.group_anomaly_events = fake_group_events

    monkeypatch.setitem(
        sys.modules,
        "services.baseline_service",
        baseline_module,
    )

    monkeypatch.setitem(
        sys.modules,
        "services.anomaly_service",
        anomaly_module,
    )

    monkeypatch.setitem(
        sys.modules,
        "services.event_service",
        event_module,
    )

    analysis_result = {
        "measurements": [],
    }

    result = anomaly_pipeline.run_anomaly_pipeline(
        analysis_result,
        measurement_type="temperature",
        baseline_start_index=0,
        baseline_end_index=4,
        window_size=6,
        alpha=0.01,
    )

    assert [call[0] for call in calls] == [
        "baseline",
        "anomaly",
        "events",
    ]

    assert result == {
        "measurement_type": "temperature",
        "baseline": fake_baseline,
        "anomaly_detection": fake_anomaly,
        "event_detection": fake_events,
    }


def test_pipeline_requires_measurement_type():
    try:
        anomaly_pipeline.run_anomaly_pipeline(
            {"measurements": []},
            measurement_type=" ",
            baseline_start_index=0,
            baseline_end_index=4,
            window_size=6,
            alpha=0.01,
        )

    except ValueError as exc:
        assert "measurement_type" in str(exc)

    else:
        raise AssertionError(
            "Expected ValueError for empty measurement type"
        )
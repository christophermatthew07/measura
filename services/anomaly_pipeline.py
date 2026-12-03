"""Orchestrate baseline, statistical anomaly detection, and event grouping."""


class AnomalyPipelineConfigurationError(ValueError):
    """Raised when required pipeline inputs are missing."""


def run_anomaly_pipeline(
    analysis_result,
    *,
    measurement_type,
    baseline_start_index,
    baseline_end_index,
    window_size,
    alpha,
):
    """Run the complete anomaly pipeline on an existing analysis result.

    Every configuration that changes statistical behavior is explicit.
    There are intentionally no universal numeric defaults for the baseline
    interval, evaluation window, or false-alarm probability.
    """

    if (
        not isinstance(measurement_type, str)
        or not measurement_type.strip()
    ):
        raise AnomalyPipelineConfigurationError(
            "measurement_type must be a non-empty string."
        )

    # Lazy imports keep this orchestration module importable independently.
    from services.baseline_service import build_baseline
    from services.anomaly_service import detect_anomalies
    from services.event_service import group_anomaly_events

    baseline = build_baseline(
        analysis_result,
        baseline_start_index,
        baseline_end_index,
    )

    anomaly_result = detect_anomalies(
        analysis_result,
        baseline,
        window_size=window_size,
        alpha=alpha,
        measurement_type=measurement_type,
    )

    event_result = group_anomaly_events(anomaly_result)

    return {
        "measurement_type": measurement_type,
        "baseline": baseline,
        "anomaly_detection": anomaly_result,
        "event_detection": event_result,
    }
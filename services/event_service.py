"""Group statistical anomaly evaluations into engineering events.

This module deliberately does not calculate thresholds or reclassify samples.
It consumes the output of services.anomaly_service.detect_anomalies().
"""

from datetime import datetime
import math


class EventInputError(ValueError):
    """Raised when anomaly evaluations do not match the expected schema."""


_VALID_STATUSES = {"normal", "warning", "critical", "skipped"}
_SEVERITY_RANK = {"warning": 1, "critical": 2}


def _parse_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return None

    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _finite_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None

    value = float(value)
    return value if math.isfinite(value) else None


def _conditions_for_window(window, alpha=None):
    """Return the anomaly drivers recorded by anomaly_service."""

    conditions = set()

    if window.get("mean_change_detected") is True:
        conditions.add("mean_shift")

    if window.get("variability_change_detected") is True:
        direction = window.get("variability_direction")

        if direction == "increase":
            conditions.add("variability_increase")
        elif direction == "decrease":
            conditions.add("variability_decrease")
        else:
            conditions.add("variability_change")

    # Compatibility fallback if explicit detection flags are absent.
    if "mean_change_detected" not in window:
        p_value = _finite_number(
            window.get("mean_p_value_adjusted")
        )

        if (
            p_value is not None
            and isinstance(alpha, (int, float))
            and not isinstance(alpha, bool)
            and p_value <= alpha
        ):
            conditions.add("mean_shift")

    if "variability_change_detected" not in window:
        p_value = _finite_number(
            window.get("variability_p_value_adjusted")
        )

        if (
            p_value is not None
            and isinstance(alpha, (int, float))
            and not isinstance(alpha, bool)
            and p_value <= alpha
        ):
            direction = window.get("variability_direction")

            if direction == "increase":
                conditions.add("variability_increase")
            elif direction == "decrease":
                conditions.add("variability_decrease")
            else:
                conditions.add("variability_change")

    return conditions


def _event_type(conditions):
    if conditions == {"mean_shift"}:
        return "mean_shift"

    if conditions == {"variability_increase"}:
        return "variability_increase"

    if conditions == {"variability_decrease"}:
        return "variability_decrease"

    if (
        "mean_shift" in conditions
        and "variability_increase" in conditions
    ):
        return "combined_anomaly"

    if len(conditions) > 1:
        return "mixed_anomaly"

    return "statistical_anomaly"


def _duration_seconds(start_timestamp, end_timestamp):
    start = _parse_timestamp(start_timestamp)
    end = _parse_timestamp(end_timestamp)

    if start is None or end is None:
        return None

    try:
        seconds = (end - start).total_seconds()
    except TypeError:
        # Naive and timezone-aware timestamps cannot be safely subtracted.
        return None

    return seconds if seconds >= 0 else None


def _strongest_evidence(windows):
    """Choose the window with the smallest available adjusted p-value."""

    best_window = None
    best_p_value = None

    for window in windows:
        candidates = [
            _finite_number(
                window.get("mean_p_value_adjusted")
            ),
            _finite_number(
                window.get("variability_p_value_adjusted")
            ),
        ]

        candidates = [
            value for value in candidates
            if value is not None
        ]

        if not candidates:
            continue

        candidate = min(candidates)

        if best_p_value is None or candidate < best_p_value:
            best_p_value = candidate
            best_window = window

    if best_window is None:
        return None

    return {
        "window_number": best_window.get("window_number"),
        "start_timestamp": best_window.get("start_timestamp"),
        "end_timestamp": best_window.get("end_timestamp"),
        "mean_difference": _finite_number(
            best_window.get("mean_difference")
        ),
        "standard_deviation_ratio": _finite_number(
            best_window.get("standard_deviation_ratio")
        ),
        "smallest_adjusted_p_value": best_p_value,
    }


def _build_event(event_number, windows, alpha=None):
    conditions = set()

    for window in windows:
        conditions.update(
            _conditions_for_window(window, alpha)
        )

    severity = max(
        (window["status"] for window in windows),
        key=lambda status: _SEVERITY_RANK[status],
    )

    first = windows[0]
    last = windows[-1]

    start_timestamp = first.get("start_timestamp")
    end_timestamp = last.get("end_timestamp")

    mean_differences = [
        abs(value)
        for value in (
            _finite_number(window.get("mean_difference"))
            for window in windows
        )
        if value is not None
    ]

    sd_ratios = [
        value
        for value in (
            _finite_number(
                window.get("standard_deviation_ratio")
            )
            for window in windows
        )
        if value is not None
    ]

    sample_count = sum(
        window.get("sample_count", 0)
        for window in windows
        if isinstance(window.get("sample_count"), int)
        and not isinstance(window.get("sample_count"), bool)
    )

    return {
        "event_id": f"EVT-{event_number:04d}",
        "event_type": _event_type(conditions),
        "severity": severity,
        "conditions": sorted(conditions),

        "start_index": first.get("start_index"),
        "end_index": last.get("end_index"),

        "start_row": first.get("start_row"),
        "end_row": last.get("end_row"),

        "start_timestamp": start_timestamp,
        "end_timestamp": end_timestamp,

        "duration_seconds": _duration_seconds(
            start_timestamp,
            end_timestamp,
        ),

        "window_count": len(windows),
        "sample_count": sample_count,

        "maximum_absolute_mean_difference": (
            max(mean_differences)
            if mean_differences
            else None
        ),

        "maximum_standard_deviation_ratio": (
            max(sd_ratios)
            if sd_ratios
            else None
        ),

        "strongest_evidence": _strongest_evidence(windows),

        "windows": [
            window.get("window_number")
            for window in windows
        ],
    }


def group_anomaly_events(anomaly_result):
    """Group adjacent Warning/Critical evaluations into events.

    Rules:
    - Adjacent warning/critical windows belong to the same event.
    - Event severity is the highest severity reached in that event.
    - Normal and skipped windows close the active event.
    - Missing index continuity also closes the active event.
    - A skipped window is never silently bridged.
    """

    if not isinstance(anomaly_result, dict):
        raise EventInputError(
            "Anomaly result must be a dictionary."
        )

    evaluations = anomaly_result.get("evaluations")

    if not isinstance(evaluations, list):
        raise EventInputError(
            "Anomaly result must contain an evaluations list."
        )

    settings = anomaly_result.get("settings") or {}
    alpha = settings.get("alpha")

    if (
        isinstance(alpha, bool)
        or not isinstance(alpha, (int, float))
    ):
        alpha = None

    events = []
    active_windows = []
    previous_end_index = None

    normal_count = 0
    warning_window_count = 0
    critical_window_count = 0
    skipped_count = 0

    def close_active_event():
        nonlocal active_windows

        if active_windows:
            events.append(
                _build_event(
                    len(events) + 1,
                    active_windows,
                    alpha,
                )
            )
            active_windows = []

    for position, window in enumerate(evaluations):

        if not isinstance(window, dict):
            raise EventInputError(
                f"Evaluation at position {position} "
                "must be a dictionary."
            )

        status = window.get("status")

        if status not in _VALID_STATUSES:
            raise EventInputError(
                f"Evaluation at position {position} "
                f"has invalid status: {status!r}."
            )

        start_index = window.get("start_index")
        end_index = window.get("end_index")

        if (
            isinstance(start_index, bool)
            or isinstance(end_index, bool)
            or not isinstance(start_index, int)
            or not isinstance(end_index, int)
            or start_index < 0
            or end_index <= start_index
        ):
            raise EventInputError(
                f"Evaluation at position {position} "
                "has invalid index bounds."
            )

        contiguous = (
            previous_end_index is None
            or start_index == previous_end_index
        )

        if not contiguous:
            close_active_event()

        if status == "normal":
            normal_count += 1
            close_active_event()

        elif status == "skipped":
            skipped_count += 1
            close_active_event()

        else:
            if status == "warning":
                warning_window_count += 1
            else:
                critical_window_count += 1

            active_windows.append(window)

        previous_end_index = end_index

    close_active_event()

    return {
        "method": "contiguous_statistical_anomaly_windows",
        "events": events,
        "summary": {
            "event_count": len(events),

            "warning_event_count": sum(
                event["severity"] == "warning"
                for event in events
            ),

            "critical_event_count": sum(
                event["severity"] == "critical"
                for event in events
            ),

            "normal_window_count": normal_count,
            "warning_window_count": warning_window_count,
            "critical_window_count": critical_window_count,
            "skipped_window_count": skipped_count,
        },
    }


def detect_events(anomaly_result):
    """Public entry point retained under the familiar detect_events name."""

    return group_anomaly_events(anomaly_result)
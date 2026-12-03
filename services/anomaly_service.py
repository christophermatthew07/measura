from datetime import datetime
import math
import warnings

from scipy.stats import levene, ttest_ind

from core.c_interface import (
    calculate_mean,
    calculate_sample_standard_deviation,
)


class AnomalyConfigurationError(ValueError):
    """Raised when anomaly-detection settings are invalid."""


class AnomalyDataError(ValueError):
    """Raised when the supplied analysis or baseline is invalid."""


def _parse_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        raise AnomalyDataError("Missing or invalid timestamp.")

    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AnomalyDataError(
            f"Invalid timestamp: {value!r}"
        ) from exc


def _validate_window(records, expected_size):
    """
    Return values and timestamps if the complete window is usable.
    Otherwise return a reason explaining why it was skipped.
    """

    if len(records) != expected_size:
        return None, None, "incomplete_window"

    values = []
    timestamps = []

    for record in records:
        if not isinstance(record, dict):
            return None, None, "invalid_record"

        if record.get("issues"):
            return None, None, "data_quality_issue"

        value = record.get("value")

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None, None, "invalid_measurement_value"

        value = float(value)

        if not math.isfinite(value):
            return None, None, "non_finite_measurement"

        try:
            timestamp = _parse_timestamp(record.get("timestamp"))
        except AnomalyDataError:
            return None, None, "invalid_timestamp"

        if timestamps:
            try:
                increasing = timestamp > timestamps[-1]
            except TypeError:
                return None, None, "inconsistent_timestamp_timezone"

            if not increasing:
                return None, None, "non_monotonic_timestamp"

        values.append(value)
        timestamps.append(timestamp)

    return values, timestamps, None


def _safe_welch_p_value(reference_values, current_values):
    """
    Welch's t-test:
    tests whether the two independent samples have different means.
    """

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        result = ttest_ind(
            reference_values,
            current_values,
            equal_var=False,
            alternative="two-sided",
        )

    p_value = float(result.pvalue)

    if math.isfinite(p_value):
        return p_value

    reference_mean = calculate_mean(reference_values)
    current_mean = calculate_mean(current_values)

    # A constant, identical pair of samples has no detectable mean change.
    if reference_mean == current_mean:
        return 1.0

    # Different constant means represent a definite difference.
    return 0.0


def _safe_brown_forsythe_p_value(reference_values, current_values):
    """
    Brown-Forsythe test:
    Levene's test with median centering, used to compare variances.
    """

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        result = levene(
            reference_values,
            current_values,
            center="median",
        )

    p_value = float(result.pvalue)

    if math.isfinite(p_value):
        return p_value

    reference_sd = calculate_sample_standard_deviation(reference_values)
    current_sd = calculate_sample_standard_deviation(current_values)

    # If the test is undefined for constant groups, compare their scales.
    if reference_sd == current_sd:
        return 1.0

    return 0.0


def _holm_adjust(p_values):
    """
    Holm-Bonferroni adjusted p-values.

    Controls the family-wise error rate across all supplied tests.
    The returned values preserve the original input order.
    """

    if not p_values:
        return []

    indexed = sorted(
        enumerate(p_values),
        key=lambda item: item[1],
    )

    number_of_tests = len(indexed)
    adjusted = [0.0] * number_of_tests
    running_maximum = 0.0

    for rank, (original_index, p_value) in enumerate(indexed):
        candidate = (number_of_tests - rank) * p_value
        running_maximum = max(running_maximum, candidate)

        adjusted[original_index] = min(1.0, running_maximum)

    return adjusted


def _validate_settings(window_size, alpha):
    if (
        isinstance(window_size, bool)
        or not isinstance(window_size, int)
        or window_size < 2
    ):
        raise AnomalyConfigurationError(
            "window_size must be an integer of at least two."
        )

    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)):
        raise AnomalyConfigurationError("alpha must be numeric.")

    if not math.isfinite(float(alpha)) or not 0 < alpha < 1:
        raise AnomalyConfigurationError(
            "alpha must be greater than 0 and less than 1."
        )


def detect_anomalies(
    analysis_result,
    baseline,
    *,
    window_size,
    alpha,
    measurement_type=None,
):
    """
    Compare sequential, non-overlapping windows against a selected baseline.

    Mean changes:
        Welch's independent two-sample t-test.

    Variability changes:
        Brown-Forsythe test (Levene test centered on the median).

    Multiple comparisons:
        Holm-Bonferroni correction across every valid test in this analysis.

    Severity:
        Critical: significant mean change AND significant variance increase.
        Warning: significant mean change OR significant variance change.
        Normal: neither test indicates a significant change.

    Important:
        alpha and window_size must be explicitly supplied by the caller.
    """

    _validate_settings(window_size, alpha)

    if not isinstance(analysis_result, dict):
        raise AnomalyDataError("Invalid analysis result.")

    records = analysis_result.get("measurements")

    if not isinstance(records, list):
        raise AnomalyDataError(
            "Analysis result does not contain a measurements list."
        )

    if not isinstance(baseline, dict):
        raise AnomalyDataError("A valid baseline is required.")

    baseline_start = baseline.get("start_index")
    baseline_end = baseline.get("end_index")

    if (
        isinstance(baseline_start, bool)
        or isinstance(baseline_end, bool)
        or not isinstance(baseline_start, int)
        or not isinstance(baseline_end, int)
    ):
        raise AnomalyDataError("Baseline indices are invalid.")

    if (
        baseline_start < 0
        or baseline_end > len(records)
        or baseline_end <= baseline_start
    ):
        raise AnomalyDataError("Baseline interval is out of range.")

    reference_records = records[baseline_start:baseline_end]

    reference_values, _, reference_error = _validate_window(
        reference_records,
        len(reference_records),
    )

    if reference_error:
        raise AnomalyDataError(
            f"Baseline is no longer valid: {reference_error}."
        )

    if len(reference_values) < 2:
        raise AnomalyDataError(
            "Baseline requires at least two valid measurements."
        )

    reference_mean = calculate_mean(reference_values)
    reference_sd = calculate_sample_standard_deviation(reference_values)

    evaluations = []
    valid_evaluations = []

    evaluation_start = baseline_end
    window_number = 0

    while evaluation_start < len(records):
        evaluation_end = min(
            evaluation_start + window_size,
            len(records),
        )

        window_records = records[evaluation_start:evaluation_end]
        window_number += 1

        values, timestamps, reason = _validate_window(
            window_records,
            window_size,
        )

        row = {
            "window_number": window_number,
            "start_index": evaluation_start,
            "end_index": evaluation_end,
            "start_row": window_records[0].get("row_number"),
            "end_row": window_records[-1].get("row_number"),
            "sample_count": len(window_records),
        }

        if reason:
            row.update({
                "status": "skipped",
                "reason": reason,
            })
            evaluations.append(row)

            evaluation_start = evaluation_end
            continue

        current_mean = calculate_mean(values)
        current_sd = calculate_sample_standard_deviation(values)

        if reference_sd > 0:
            standard_deviation_ratio = current_sd / reference_sd
            zero_variance_baseline = False

        elif current_sd > 0:
            standard_deviation_ratio = None
            zero_variance_baseline = True

        else:
            standard_deviation_ratio = 1.0
            zero_variance_baseline = True

        mean_p_value = _safe_welch_p_value(
            reference_values,
            values,
        )

        variability_p_value = _safe_brown_forsythe_p_value(
            reference_values,
            values,
        )

        row.update({
            "status": "pending_statistical_correction",
            "start_timestamp": timestamps[0].isoformat(),
            "end_timestamp": timestamps[-1].isoformat(),
            "current_mean": current_mean,
            "current_standard_deviation": current_sd,
            "mean_difference": current_mean - reference_mean,
            "standard_deviation_ratio": standard_deviation_ratio,
            "mean_p_value_raw": mean_p_value,
            "variability_p_value_raw": variability_p_value,
            "zero_variance_baseline": zero_variance_baseline,
        })

        evaluations.append(row)
        valid_evaluations.append(row)

        evaluation_start = evaluation_end

    # Correct all mean and variability tests together.
    # This accounts for multiple windows and both test types.
    all_p_values = []

    for row in valid_evaluations:
        all_p_values.append(row["mean_p_value_raw"])
        all_p_values.append(row["variability_p_value_raw"])

    adjusted_p_values = _holm_adjust(all_p_values)

    for index, row in enumerate(valid_evaluations):
        adjusted_mean_p = adjusted_p_values[index * 2]
        adjusted_variability_p = adjusted_p_values[index * 2 + 1]

        mean_change = adjusted_mean_p <= alpha
        variability_change = adjusted_variability_p <= alpha

        current_sd = row["current_standard_deviation"]

        if current_sd > reference_sd:
            variability_direction = "increase"
        elif current_sd < reference_sd:
            variability_direction = "decrease"
        else:
            variability_direction = "unchanged"

        variability_increase = (
            variability_change
            and variability_direction == "increase"
        )

        if mean_change and variability_increase:
            status = "critical"
        elif mean_change or variability_change:
            status = "warning"
        else:
            status = "normal"

        row.update({
            "status": status,
            "mean_p_value_adjusted": adjusted_mean_p,
            "variability_p_value_adjusted": adjusted_variability_p,
            "mean_change_detected": mean_change,
            "variability_change_detected": variability_change,
            "variability_direction": variability_direction,
        })

    status_counts = {
        "normal": 0,
        "warning": 0,
        "critical": 0,
        "skipped": 0,
    }

    for row in evaluations:
        status_counts[row["status"]] += 1

    return {
        "method": "welch_mean_and_brown_forsythe_variability",
        "measurement_type": measurement_type,
        "baseline": {
            "start_index": baseline_start,
            "end_index": baseline_end,
            "sample_count": len(reference_values),
            "mean": reference_mean,
            "standard_deviation": reference_sd,
        },
        "settings": {
            "window_size": window_size,
            "alpha": float(alpha),
            "multiple_testing_correction": "holm",
        },
        "severity_policy": {
            "normal": "No statistically significant change detected.",
            "warning": (
                "A significant mean or variance change was detected."
            ),
            "critical": (
                "A significant mean change and variance increase "
                "were both detected."
            ),
            "note": (
                "Statistical severity is not a physical safety diagnosis."
            ),
        },
        "assumptions": [
            (
                "The baseline is a known-normal reference interval "
                "selected by the user."
            ),
            (
                "The tests treat baseline and evaluation observations "
                "as independent samples."
            ),
            (
                "Strong serial correlation can invalidate ordinary "
                "two-sample test p-values."
            ),
        ],
        "summary": status_counts,
        "evaluations": evaluations,
    }
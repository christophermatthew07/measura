
"""
Integration tests for the Measura C engine.
"""

import math

import pytest

from core.c_interface import (
    calculate_mean,
    calculate_min_max,
    calculate_sample_standard_deviation,
    calculate_max_abs_rate_of_change,
    validate_thresholds,
    classify_measurement,
)


VOLTAGES = [
    12.0,
    12.2,
    12.1,
    12.5,
    12.4,
    12.8,
]

TIMESTAMPS = [
    0.0,
    1.0,
    2.0,
    3.0,
    4.0,
    5.0,
]


# ==========================================
# 1. STATISTICAL FUNCTIONS
# ==========================================

def test_mean():
    assert math.isclose(
        calculate_mean(VOLTAGES),
        12.3333333333,
        rel_tol=1e-9,
    )


def test_min_max():
    minimum, maximum = calculate_min_max(VOLTAGES)

    assert minimum == 12.0
    assert maximum == 12.8


def test_sample_standard_deviation():
    result = calculate_sample_standard_deviation(VOLTAGES)

    assert math.isclose(
        result,
        0.2943920289,
        rel_tol=1e-9,
    )


# ==========================================
# 2. TIME-SERIES FUNCTION
# ==========================================

def test_max_abs_rate_of_change():
    result = calculate_max_abs_rate_of_change(
        VOLTAGES,
        TIMESTAMPS,
    )

    assert math.isclose(result, 0.4, abs_tol=1e-12)


def test_rate_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        calculate_max_abs_rate_of_change(
            [12.0, 12.2],
            [0.0],
        )


def test_rate_rejects_duplicate_timestamps():
    with pytest.raises(ValueError):
        calculate_max_abs_rate_of_change(
            [12.0, 12.2, 12.4],
            [0.0, 1.0, 1.0],
        )


# ==========================================
# 3. THRESHOLD FUNCTIONS
# ==========================================

def test_valid_threshold_configuration():
    validate_thresholds(
        lower_warning=11.0,
        upper_warning=13.0,
        lower_critical=10.0,
        upper_critical=15.0,
    )


def test_invalid_threshold_configuration():
    with pytest.raises(ValueError):
        validate_thresholds(
            lower_warning=11.0,
            upper_warning=9.0,
            lower_critical=10.0,
            upper_critical=15.0,
        )


def test_normal_classification():
    result = classify_measurement(
        12.0,
        lower_warning=11.0,
        upper_warning=13.0,
        lower_critical=10.0,
        upper_critical=15.0,
    )

    assert result == "normal"


def test_warning_classification():
    result = classify_measurement(
        13.0,
        lower_warning=11.0,
        upper_warning=13.0,
        lower_critical=10.0,
        upper_critical=15.0,
    )

    assert result == "warning"


def test_critical_classification():
    result = classify_measurement(
        15.0,
        lower_warning=11.0,
        upper_warning=13.0,
        lower_critical=10.0,
        upper_critical=15.0,
    )

    assert result == "critical"


# ==========================================
# 4. INVALID NUMERICAL INPUT
# ==========================================

def test_mean_rejects_non_finite_data():
    with pytest.raises(ValueError):
        calculate_mean([12.0, float("nan"), 12.5])

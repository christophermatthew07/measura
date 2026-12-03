
#include "analysis.h"

#include <float.h>
#include <math.h>


/* ==========================================
   1. MEAN
   ========================================== */

MeasuraStatus measura_mean(
    const double *values,
    size_t count,
    double *result
) {

    if (values == NULL || result == NULL || count == 0) {
        return MEASURA_INVALID_ARGUMENT;
    }

    long double sum = 0.0L;

    for (size_t i = 0; i < count; i++) {

        if (!isfinite(values[i])) {
            return MEASURA_INVALID_DATA;
        }

        sum += (long double) values[i];
    }

    long double mean = sum / (long double) count;

    if (!isfinite(mean) || fabsl(mean) > DBL_MAX) {
        return MEASURA_INVALID_DATA;
    }

    *result = (double) mean;

    return MEASURA_STATUS_OK;
}


/* ==========================================
   2. MINIMUM AND MAXIMUM
   ========================================== */

MeasuraStatus measura_min_max(
    const double *values,
    size_t count,
    double *minimum,
    double *maximum
) {

    if (
        values == NULL ||
        minimum == NULL ||
        maximum == NULL ||
        count == 0
    ) {
        return MEASURA_INVALID_ARGUMENT;
    }

    if (!isfinite(values[0])) {
        return MEASURA_INVALID_DATA;
    }

    double min_value = values[0];
    double max_value = values[0];

    for (size_t i = 1; i < count; i++) {

        if (!isfinite(values[i])) {
            return MEASURA_INVALID_DATA;
        }

        if (values[i] < min_value) {
            min_value = values[i];
        }

        if (values[i] > max_value) {
            max_value = values[i];
        }
    }

    *minimum = min_value;
    *maximum = max_value;

    return MEASURA_STATUS_OK;
}


/* ==========================================
   3. SAMPLE STANDARD DEVIATION
   ========================================== */

MeasuraStatus measura_sample_standard_deviation(
    const double *values,
    size_t count,
    double *result
) {

    if (values == NULL || result == NULL || count < 2) {
        return MEASURA_INVALID_ARGUMENT;
    }

    long double mean = 0.0L;
    long double m2 = 0.0L;

    for (size_t i = 0; i < count; i++) {

        if (!isfinite(values[i])) {
            return MEASURA_INVALID_DATA;
        }

        long double x = (long double) values[i];

        long double delta = x - mean;

        mean += delta / (long double) (i + 1);

        long double delta2 = x - mean;

        m2 += delta * delta2;
    }

    long double variance =
        m2 / (long double) (count - 1);

    if (!isfinite(variance) || variance < 0.0L) {
        return MEASURA_INVALID_DATA;
    }

    long double standard_deviation = sqrtl(variance);

    if (
        !isfinite(standard_deviation) ||
        standard_deviation > DBL_MAX
    ) {
        return MEASURA_INVALID_DATA;
    }

    *result = (double) standard_deviation;

    return MEASURA_STATUS_OK;
}


/* ==========================================
   4. MAXIMUM ABSOLUTE RATE OF CHANGE
   ========================================== */

MeasuraStatus measura_max_abs_rate_of_change(
    const double *values,
    const double *timestamps_seconds,
    size_t count,
    double *result
) {

    if (
        values == NULL ||
        timestamps_seconds == NULL ||
        result == NULL ||
        count < 2
    ) {
        return MEASURA_INVALID_ARGUMENT;
    }

    double max_rate = 0.0;

    for (size_t i = 0; i < count; i++) {

        if (
            !isfinite(values[i]) ||
            !isfinite(timestamps_seconds[i])
        ) {
            return MEASURA_INVALID_DATA;
        }

        if (i == 0) {
            continue;
        }

        long double delta_time =
            (long double) timestamps_seconds[i] -
            (long double) timestamps_seconds[i - 1];

        if (delta_time <= 0.0L) {
            return MEASURA_INVALID_DATA;
        }

        long double delta_value =
            (long double) values[i] -
            (long double) values[i - 1];

        long double rate =
            fabsl(delta_value / delta_time);

        if (!isfinite(rate) || rate > DBL_MAX) {
            return MEASURA_INVALID_DATA;
        }

        if ((double) rate > max_rate) {
            max_rate = (double) rate;
        }
    }

    *result = max_rate;

    return MEASURA_STATUS_OK;
}


/* ==========================================
   5. THRESHOLD VALIDATION
   ========================================== */

MeasuraStatus measura_validate_thresholds(
    const MeasuraThresholds *thresholds
) {

    if (thresholds == NULL) {
        return MEASURA_INVALID_ARGUMENT;
    }

    /* Check whether all flags are 0 or 1. */

    if (
        (thresholds->has_lower_warning != 0 &&
         thresholds->has_lower_warning != 1) ||

        (thresholds->has_upper_warning != 0 &&
         thresholds->has_upper_warning != 1) ||

        (thresholds->has_lower_critical != 0 &&
         thresholds->has_lower_critical != 1) ||

        (thresholds->has_upper_critical != 0 &&
         thresholds->has_upper_critical != 1)
    ) {
        return MEASURA_INVALID_THRESHOLDS;
    }


    /* Check enabled threshold values. */

    if (
        (thresholds->has_lower_warning &&
         !isfinite(thresholds->lower_warning)) ||

        (thresholds->has_upper_warning &&
         !isfinite(thresholds->upper_warning)) ||

        (thresholds->has_lower_critical &&
         !isfinite(thresholds->lower_critical)) ||

        (thresholds->has_upper_critical &&
         !isfinite(thresholds->upper_critical))
    ) {
        return MEASURA_INVALID_THRESHOLDS;
    }


    /* Lower critical must not exceed lower warning. */

    if (
        thresholds->has_lower_critical &&
        thresholds->has_lower_warning &&
        thresholds->lower_critical >
        thresholds->lower_warning
    ) {
        return MEASURA_INVALID_THRESHOLDS;
    }


    /* Upper warning must not exceed upper critical. */

    if (
        thresholds->has_upper_warning &&
        thresholds->has_upper_critical &&
        thresholds->upper_warning >
        thresholds->upper_critical
    ) {
        return MEASURA_INVALID_THRESHOLDS;
    }


    /* Check that lower and upper zones do not overlap. */

    if (
        thresholds->has_lower_warning &&
        thresholds->has_upper_warning &&
        thresholds->lower_warning >=
        thresholds->upper_warning
    ) {
        return MEASURA_INVALID_THRESHOLDS;
    }

    if (
        thresholds->has_lower_critical &&
        thresholds->has_upper_critical &&
        thresholds->lower_critical >=
        thresholds->upper_critical
    ) {
        return MEASURA_INVALID_THRESHOLDS;
    }

    if (
        thresholds->has_lower_critical &&
        thresholds->has_upper_warning &&
        thresholds->lower_critical >=
        thresholds->upper_warning
    ) {
        return MEASURA_INVALID_THRESHOLDS;
    }

    if (
        thresholds->has_lower_warning &&
        thresholds->has_upper_critical &&
        thresholds->lower_warning >=
        thresholds->upper_critical
    ) {
        return MEASURA_INVALID_THRESHOLDS;
    }

    return MEASURA_STATUS_OK;
}


/* ==========================================
   6. MEASUREMENT CLASSIFICATION
   ========================================== */

MeasuraStatus measura_classify_value(
    double value,
    const MeasuraThresholds *thresholds,
    MeasuraSeverity *severity
) {

    if (thresholds == NULL || severity == NULL) {
        return MEASURA_INVALID_ARGUMENT;
    }

    if (!isfinite(value)) {
        return MEASURA_INVALID_DATA;
    }

    MeasuraStatus status =
        measura_validate_thresholds(thresholds);

    if (status != MEASURA_STATUS_OK) {
        return status;
    }


    /* Critical conditions have priority. */

    if (
        (thresholds->has_lower_critical &&
         value <= thresholds->lower_critical) ||

        (thresholds->has_upper_critical &&
         value >= thresholds->upper_critical)
    ) {
        *severity = MEASURA_CRITICAL;

        return MEASURA_STATUS_OK;
    }


    /* Check warning conditions. */

    if (
        (thresholds->has_lower_warning &&
         value <= thresholds->lower_warning) ||

        (thresholds->has_upper_warning &&
         value >= thresholds->upper_warning)
    ) {
        *severity = MEASURA_WARNING;

        return MEASURA_STATUS_OK;
    }


    *severity = MEASURA_NORMAL;

    return MEASURA_STATUS_OK;
}

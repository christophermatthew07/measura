
#include <assert.h>
#include <math.h>
#include <stdio.h>

#include "analysis.h"


static void assert_near(
    double actual,
    double expected,
    double tolerance
) {
    assert(fabs(actual - expected) < tolerance);
}


int main(void) {

    /* ======================================
       1. TEST MEASUREMENT DATA
       ====================================== */

    double values[] = {
        12.0, 12.2, 12.1, 12.5, 12.4, 12.8
    };

    double timestamps[] = {
        0.0, 1.0, 2.0, 3.0, 4.0, 5.0
    };

    size_t count = sizeof(values) / sizeof(values[0]);


    /* ======================================
       2. TEST MEAN
       ====================================== */

    double mean = 0.0;

    assert(
        measura_mean(values, count, &mean)
        == MEASURA_STATUS_OK
    );

    assert_near(mean, 12.3333333333, 1e-9);


    /* ======================================
       3. TEST MINIMUM AND MAXIMUM
       ====================================== */

    double minimum = 0.0;
    double maximum = 0.0;

    assert(
        measura_min_max(
            values,
            count,
            &minimum,
            &maximum
        ) == MEASURA_STATUS_OK
    );

    assert_near(minimum, 12.0, 1e-12);
    assert_near(maximum, 12.8, 1e-12);


    /* ======================================
       4. TEST SAMPLE STANDARD DEVIATION
       ====================================== */

    double standard_deviation = 0.0;

    assert(
        measura_sample_standard_deviation(
            values,
            count,
            &standard_deviation
        ) == MEASURA_STATUS_OK
    );

    assert_near(
        standard_deviation,
        0.2943920289,
        1e-9
    );


    /* ======================================
       5. TEST RATE OF CHANGE
       ====================================== */

    double max_rate = 0.0;

    assert(
        measura_max_abs_rate_of_change(
            values,
            timestamps,
            count,
            &max_rate
        ) == MEASURA_STATUS_OK
    );

    assert_near(max_rate, 0.4, 1e-12);


    /* ======================================
       6. TEST THRESHOLD CLASSIFICATION
       ====================================== */

    MeasuraThresholds thresholds = {
        .has_lower_warning = 1,
        .lower_warning = 11.0,

        .has_upper_warning = 1,
        .upper_warning = 13.0,

        .has_lower_critical = 1,
        .lower_critical = 10.0,

        .has_upper_critical = 1,
        .upper_critical = 15.0
    };

    assert(
        measura_validate_thresholds(&thresholds)
        == MEASURA_STATUS_OK
    );


    MeasuraSeverity severity;

    assert(
        measura_classify_value(
            12.0,
            &thresholds,
            &severity
        ) == MEASURA_STATUS_OK
    );

    assert(severity == MEASURA_NORMAL);


    assert(
        measura_classify_value(
            13.0,
            &thresholds,
            &severity
        ) == MEASURA_STATUS_OK
    );

    assert(severity == MEASURA_WARNING);


    assert(
        measura_classify_value(
            15.0,
            &thresholds,
            &severity
        ) == MEASURA_STATUS_OK
    );

    assert(severity == MEASURA_CRITICAL);


    /* ======================================
       7. TEST INVALID TIMESTAMPS
       ====================================== */

    double invalid_timestamps[] = {
        0.0, 1.0, 1.0, 3.0, 4.0, 5.0
    };

    assert(
        measura_max_abs_rate_of_change(
            values,
            invalid_timestamps,
            count,
            &max_rate
        ) == MEASURA_INVALID_DATA
    );


    /* ======================================
       8. TEST INVALID THRESHOLDS
       ====================================== */

    MeasuraThresholds invalid_thresholds = thresholds;

    invalid_thresholds.upper_warning = 9.0;

    assert(
        measura_validate_thresholds(
            &invalid_thresholds
        ) == MEASURA_INVALID_THRESHOLDS
    );


    printf("All C engine tests passed.\n");

    return 0;
}

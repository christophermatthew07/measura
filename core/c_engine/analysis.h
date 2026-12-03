
#ifndef MEASURA_ANALYSIS_H
#define MEASURA_ANALYSIS_H

#include <stddef.h>

/* Export functions when building a Windows DLL. */
#ifdef _WIN32
    #define MEASURA_API __declspec(dllexport)
#else
    #define MEASURA_API
#endif

#ifdef __cplusplus
extern "C" {
#endif


/* ==========================================
   1. STATUS CODES
   ========================================== */

typedef enum {
    MEASURA_STATUS_OK = 0,
    MEASURA_INVALID_ARGUMENT = 1,
    MEASURA_INVALID_DATA = 2,
    MEASURA_INVALID_THRESHOLDS = 3
} MeasuraStatus;


/* ==========================================
   2. MEASUREMENT SEVERITY
   ========================================== */

typedef enum {
    MEASURA_NORMAL = 0,
    MEASURA_WARNING = 1,
    MEASURA_CRITICAL = 2
} MeasuraSeverity;


/* ==========================================
   3. THRESHOLD CONFIGURATION
   ========================================== */

typedef struct {

    int has_lower_warning;
    double lower_warning;

    int has_upper_warning;
    double upper_warning;

    int has_lower_critical;
    double lower_critical;

    int has_upper_critical;
    double upper_critical;

} MeasuraThresholds;


/* ==========================================
   4. NUMERICAL FUNCTIONS
   ========================================== */

MEASURA_API MeasuraStatus measura_mean(
    const double *values,
    size_t count,
    double *result
);


MEASURA_API MeasuraStatus measura_min_max(
    const double *values,
    size_t count,
    double *minimum,
    double *maximum
);


MEASURA_API MeasuraStatus measura_sample_standard_deviation(
    const double *values,
    size_t count,
    double *result
);


MEASURA_API MeasuraStatus measura_max_abs_rate_of_change(
    const double *values,
    const double *timestamps_seconds,
    size_t count,
    double *result
);


/* ==========================================
   5. THRESHOLD FUNCTIONS
   ========================================== */

MEASURA_API MeasuraStatus measura_validate_thresholds(
    const MeasuraThresholds *thresholds
);


MEASURA_API MeasuraStatus measura_classify_value(
    double value,
    const MeasuraThresholds *thresholds,
    MeasuraSeverity *severity
);


#ifdef __cplusplus
}
#endif

#endif

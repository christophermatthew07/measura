
"""
Measura - C Computational Engine Interface

Loads the compiled C library and exposes its numerical
functions through Python-friendly interfaces.
"""

import ctypes
from pathlib import Path


# ==========================================
# 1. LOAD THE COMPILED C LIBRARY
# ==========================================

DLL_PATH = (
    Path(__file__).resolve().parent
    / "c_engine"
    / "analysis.dll"
)

if not DLL_PATH.is_file():
    raise FileNotFoundError(
        f"C computational library not found: {DLL_PATH}"
    )

try:
    _lib = ctypes.CDLL(str(DLL_PATH))

except OSError as error:
    raise OSError(
        f"Could not load Measura C library: {DLL_PATH}. "
        "Check the compiler runtime dependencies."
    ) from error


# ==========================================
# 2. DEFINE C STRUCTURES
# ==========================================

class _CThresholds(ctypes.Structure):
    """
    Python representation of MeasuraThresholds
    defined in analysis.h.
    """

    _fields_ = [
        ("has_lower_warning", ctypes.c_int),
        ("lower_warning", ctypes.c_double),

        ("has_upper_warning", ctypes.c_int),
        ("upper_warning", ctypes.c_double),

        ("has_lower_critical", ctypes.c_int),
        ("lower_critical", ctypes.c_double),

        ("has_upper_critical", ctypes.c_int),
        ("upper_critical", ctypes.c_double),
    ]


# ==========================================
# 3. DEFINE FUNCTION SIGNATURES
# ==========================================

_DOUBLE_POINTER = ctypes.POINTER(ctypes.c_double)

_lib.measura_mean.argtypes = [
    _DOUBLE_POINTER,
    ctypes.c_size_t,
    _DOUBLE_POINTER,
]
_lib.measura_mean.restype = ctypes.c_int


_lib.measura_min_max.argtypes = [
    _DOUBLE_POINTER,
    ctypes.c_size_t,
    _DOUBLE_POINTER,
    _DOUBLE_POINTER,
]
_lib.measura_min_max.restype = ctypes.c_int


_lib.measura_sample_standard_deviation.argtypes = [
    _DOUBLE_POINTER,
    ctypes.c_size_t,
    _DOUBLE_POINTER,
]
_lib.measura_sample_standard_deviation.restype = ctypes.c_int


_lib.measura_max_abs_rate_of_change.argtypes = [
    _DOUBLE_POINTER,
    _DOUBLE_POINTER,
    ctypes.c_size_t,
    _DOUBLE_POINTER,
]
_lib.measura_max_abs_rate_of_change.restype = ctypes.c_int


_lib.measura_validate_thresholds.argtypes = [
    ctypes.POINTER(_CThresholds),
]
_lib.measura_validate_thresholds.restype = ctypes.c_int


_lib.measura_classify_value.argtypes = [
    ctypes.c_double,
    ctypes.POINTER(_CThresholds),
    ctypes.POINTER(ctypes.c_int),
]
_lib.measura_classify_value.restype = ctypes.c_int


# ==========================================
# 4. STATUS HANDLING
# ==========================================

_STATUS_OK = 0
_INVALID_ARGUMENT = 1
_INVALID_DATA = 2
_INVALID_THRESHOLDS = 3


def _check_status(status: int, operation: str) -> None:
    """Translate C status codes into Python exceptions."""

    if status == _STATUS_OK:
        return

    if status == _INVALID_ARGUMENT:
        raise ValueError(
            f"{operation}: invalid argument."
        )

    if status == _INVALID_DATA:
        raise ValueError(
            f"{operation}: invalid numerical data."
        )

    if status == _INVALID_THRESHOLDS:
        raise ValueError(
            f"{operation}: invalid threshold configuration."
        )

    raise RuntimeError(
        f"{operation}: unexpected C status code {status}."
    )


# ==========================================
# 5. CONVERT PYTHON VALUES TO C ARRAYS
# ==========================================

def _to_double_array(values, name: str, minimum_count: int = 1):
    """Convert an iterable of Python numbers into a C double array."""

    try:
        converted = [float(value) for value in values]

    except (TypeError, ValueError) as error:
        raise ValueError(
            f"{name} must contain numerical values."
        ) from error

    if len(converted) < minimum_count:
        raise ValueError(
            f"{name} requires at least {minimum_count} values."
        )

    array_type = ctypes.c_double * len(converted)

    return array_type(*converted)


# ==========================================
# 6. BUILD C THRESHOLD STRUCTURE
# ==========================================

def _build_thresholds(
    *,
    lower_warning=None,
    upper_warning=None,
    lower_critical=None,
    upper_critical=None,
):
    """Build the C threshold structure from Python arguments."""

    def make_value(value):
        return 0.0 if value is None else float(value)

    return _CThresholds(
        int(lower_warning is not None),
        make_value(lower_warning),

        int(upper_warning is not None),
        make_value(upper_warning),

        int(lower_critical is not None),
        make_value(lower_critical),

        int(upper_critical is not None),
        make_value(upper_critical),
    )


# ==========================================
# 7. PUBLIC NUMERICAL FUNCTIONS
# ==========================================

def calculate_mean(values) -> float:
    """Calculate the arithmetic mean using C."""

    data = _to_double_array(values, "values")

    result = ctypes.c_double()

    status = _lib.measura_mean(
        data,
        len(data),
        ctypes.byref(result),
    )

    _check_status(status, "Mean calculation")

    return result.value


def calculate_min_max(values) -> tuple[float, float]:
    """Calculate minimum and maximum using C."""

    data = _to_double_array(values, "values")

    minimum = ctypes.c_double()
    maximum = ctypes.c_double()

    status = _lib.measura_min_max(
        data,
        len(data),
        ctypes.byref(minimum),
        ctypes.byref(maximum),
    )

    _check_status(status, "Min/max calculation")

    return minimum.value, maximum.value


def calculate_sample_standard_deviation(values) -> float:
    """Calculate sample standard deviation using C."""

    data = _to_double_array(
        values,
        "values",
        minimum_count=2,
    )

    result = ctypes.c_double()

    status = _lib.measura_sample_standard_deviation(
        data,
        len(data),
        ctypes.byref(result),
    )

    _check_status(status, "Standard deviation calculation")

    return result.value


def calculate_max_abs_rate_of_change(
    values,
    timestamps_seconds,
) -> float:
    """Calculate maximum absolute rate of change using C."""

    data = _to_double_array(
        values,
        "values",
        minimum_count=2,
    )

    timestamps = _to_double_array(
        timestamps_seconds,
        "timestamps",
        minimum_count=2,
    )

    if len(data) != len(timestamps):
        raise ValueError(
            "Values and timestamps must have equal lengths."
        )

    result = ctypes.c_double()

    status = _lib.measura_max_abs_rate_of_change(
        data,
        timestamps,
        len(data),
        ctypes.byref(result),
    )

    _check_status(status, "Rate of change calculation")

    return result.value


# ==========================================
# 8. PUBLIC THRESHOLD FUNCTIONS
# ==========================================

def validate_thresholds(
    *,
    lower_warning=None,
    upper_warning=None,
    lower_critical=None,
    upper_critical=None,
) -> None:
    """Validate threshold configuration using C."""

    thresholds = _build_thresholds(
        lower_warning=lower_warning,
        upper_warning=upper_warning,
        lower_critical=lower_critical,
        upper_critical=upper_critical,
    )

    status = _lib.measura_validate_thresholds(
        ctypes.byref(thresholds)
    )

    _check_status(status, "Threshold validation")


def classify_measurement(
    value: float,
    *,
    lower_warning=None,
    upper_warning=None,
    lower_critical=None,
    upper_critical=None,
) -> str:
    """Classify a measurement using the C threshold engine."""

    thresholds = _build_thresholds(
        lower_warning=lower_warning,
        upper_warning=upper_warning,
        lower_critical=lower_critical,
        upper_critical=upper_critical,
    )

    severity = ctypes.c_int()

    status = _lib.measura_classify_value(
        float(value),
        ctypes.byref(thresholds),
        ctypes.byref(severity),
    )

    _check_status(status, "Measurement classification")

    severity_names = {
        0: "normal",
        1: "warning",
        2: "critical",
    }

    if severity.value not in severity_names:
        raise RuntimeError(
            f"Unknown severity returned by C: {severity.value}"
        )

    return severity_names[severity.value]

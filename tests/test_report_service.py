
from services.report_service import generate_analysis_report


def test_generate_pdf_report(tmp_path):
    record = {
        "id": "test-report-001",
        "created_at": "2026-12-03T10:00:00+00:00",
        "filename": "temperature.csv",
        "measurement_type": "temperature",
        "unit": "°C",

        "analysis": {
            "total_samples": 4,

            "measurements": [
                {
                    "row_number": 2,
                    "timestamp": "2026-12-03T10:00:00",
                    "value": 24.0,
                },
                {
                    "row_number": 3,
                    "timestamp": "2026-12-03T10:01:00",
                    "value": 24.2,
                },
                {
                    "row_number": 4,
                    "timestamp": "2026-12-03T10:02:00",
                    "value": 25.0,
                },
                {
                    "row_number": 5,
                    "timestamp": "2026-12-03T10:03:00",
                    "value": 25.2,
                },
            ],

            "statistics": {
                "valid_numeric_samples": 4,
                "mean": 24.6,
                "median": 24.6,
                "minimum": 24.0,
                "maximum": 25.2,
                "range": 1.2,
                "sample_standard_deviation": 0.6,
                "maximum_absolute_rate_of_change": 0.8,
            },

            "data_quality": {
                "total_rows": 4,
                "rows_with_issues": 0,
                "summary": {},
                "issues": [],
            },
        },

        "pipeline": {
            "baseline": {
                "method": "user_selected_reference_interval",
                "start_index": 0,
                "end_index": 2,
                "sample_count": 2,
                "mean": 24.1,
                "standard_deviation": 0.14,
                "start_timestamp": "2026-12-03T10:00:00",
                "end_timestamp": "2026-12-03T10:01:00",
            },

            "anomaly_detection": {
                "method": "welch_mean_and_brown_forsythe_variability",

                "settings": {
                    "window_size": 2,
                    "alpha": 0.05,
                    "multiple_testing_correction": "holm",
                },

                "summary": {
                    "normal": 0,
                    "warning": 1,
                    "critical": 0,
                    "skipped": 0,
                },

                "evaluations": [
                    {
                        "window_number": 1,
                        "start_row": 4,
                        "end_row": 5,
                        "mean_difference": 1.0,
                        "mean_p_value_adjusted": 0.04,
                        "variability_p_value_adjusted": 0.5,
                        "status": "warning",
                    },
                ],

                "assumptions": [
                    "Observations are treated as independent samples.",
                ],
            },

            "event_detection": {
                "events": [],
            },
        },
    }

    output_path = tmp_path / "measura_report.pdf"

    result = generate_analysis_report(
        record,
        output_path,
    )

    assert result.exists()
    assert result.stat().st_size > 1000
    assert result.read_bytes().startswith(b"%PDF-")

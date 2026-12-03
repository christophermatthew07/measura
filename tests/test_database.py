
from database.db import init_db
from database.models import (
    get_analysis,
    list_analyses,
    save_analysis,
    save_pipeline,
    save_report_path,
)


def test_analysis_persistence_round_trip(tmp_path):
    db_path = tmp_path / "test_measura.sqlite3"

    init_db(db_path)

    analysis_result = {
        "total_samples": 3,
        "statistics": {
            "valid_numeric_samples": 3,
            "mean": 24.5,
        },
        "measurements": [
            {
                "row_number": 2,
                "timestamp": "2026-12-03T10:00:00",
                "value": 24.0,
                "issues": [],
            },
            {
                "row_number": 3,
                "timestamp": "2026-12-03T10:01:00",
                "value": 24.5,
                "issues": [],
            },
            {
                "row_number": 4,
                "timestamp": "2026-12-03T10:02:00",
                "value": 25.0,
                "issues": [],
            },
        ],
    }

    save_analysis(
        analysis_id="test-analysis",
        filename="temperature.csv",
        measurement_type="temperature",
        unit="°C",
        analysis_result=analysis_result,
        db_path=db_path,
    )

    record = get_analysis(
        "test-analysis",
        db_path=db_path,
    )

    assert record is not None
    assert record["analysis"] == analysis_result
    assert record["pipeline"] is None
    assert record["status"] == "uploaded"

    pipeline = {
        "baseline": {
            "mean": 24.25,
        },
        "anomaly_detection": {
            "evaluations": [],
        },
        "event_detection": {
            "events": [],
        },
    }

    configuration = {
        "baseline_start_index": 0,
        "baseline_end_index": 2,
        "window_size": 2,
        "alpha": 0.05,
    }

    save_pipeline(
        "test-analysis",
        configuration,
        pipeline,
        db_path=db_path,
    )

    record = get_analysis(
        "test-analysis",
        db_path=db_path,
    )

    assert record["status"] == "analysed"
    assert record["pipeline"] == pipeline
    assert record["configuration"] == configuration

    history = list_analyses(db_path=db_path)

    assert len(history) == 1
    assert history[0]["id"] == "test-analysis"

    report_path = tmp_path / "test-report.pdf"

    save_report_path(
        "test-analysis",
        report_path,
        db_path=db_path,
    )

    record = get_analysis(
        "test-analysis",
        db_path=db_path,
    )

    assert record["report_path"] == str(report_path)

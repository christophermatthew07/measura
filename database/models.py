
"""Data access functions for Measura analysis records."""

import json
from datetime import datetime, timezone

from database.db import get_connection


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _to_json(value):
    """Serialize strict JSON; reject NaN and Infinity."""
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )


def _from_json(value):
    return json.loads(value) if value else None


def save_analysis(
    analysis_id,
    filename,
    measurement_type,
    unit,
    analysis_result,
    db_path=None,
):
    """Persist an uploaded and validated measurement dataset."""

    now = _now()

    statistics = analysis_result.get("statistics", {})

    with get_connection(db_path) as connection:
        connection.execute(
            """
            INSERT INTO analyses (
                id,
                created_at,
                updated_at,
                filename,
                measurement_type,
                unit,
                status,
                total_samples,
                valid_numeric_samples,
                analysis_json
            )
            VALUES (?, ?, ?, ?, ?, ?, 'uploaded', ?, ?, ?)
            """,
            (
                analysis_id,
                now,
                now,
                filename,
                measurement_type,
                unit,
                analysis_result.get("total_samples", 0),
                statistics.get("valid_numeric_samples", 0),
                _to_json(analysis_result),
            ),
        )


def save_pipeline(
    analysis_id,
    configuration,
    pipeline_result,
    db_path=None,
):
    """Persist anomaly detection and event detection results."""

    now = _now()

    with get_connection(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE analyses
            SET
                updated_at = ?,
                status = 'analysed',
                config_json = ?,
                pipeline_json = ?
            WHERE id = ?
            """,
            (
                now,
                _to_json(configuration),
                _to_json(pipeline_result),
                analysis_id,
            ),
        )

        if cursor.rowcount != 1:
            raise LookupError(
                f"Analysis not found: {analysis_id}"
            )


def get_analysis(analysis_id, db_path=None):
    """Retrieve one complete analysis session."""

    with get_connection(db_path) as connection:
        row = connection.execute(
            """
            SELECT *
            FROM analyses
            WHERE id = ?
            """,
            (analysis_id,),
        ).fetchone()

    if row is None:
        return None

    record = dict(row)

    record["analysis"] = _from_json(record.pop("analysis_json"))
    record["pipeline"] = _from_json(record.pop("pipeline_json"))
    record["configuration"] = _from_json(record.pop("config_json"))

    return record


def list_analyses(limit=100, db_path=None):
    """Return recent analysis sessions for the local history page."""

    limit = max(1, min(int(limit), 500))

    with get_connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                created_at,
                updated_at,
                filename,
                measurement_type,
                unit,
                status,
                total_samples,
                valid_numeric_samples
            FROM analyses
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [dict(row) for row in rows]


def save_report_path(analysis_id, report_path, db_path=None):
    """Remember the generated PDF report location."""

    with get_connection(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE analyses
            SET
                report_path = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                str(report_path),
                _now(),
                analysis_id,
            ),
        )

        if cursor.rowcount != 1:
            raise LookupError(
                f"Analysis not found: {analysis_id}"
            )


def delete_analysis(analysis_id, db_path=None):
    """Delete one analysis record."""

    with get_connection(db_path) as connection:
        connection.execute(
            "DELETE FROM analyses WHERE id = ?",
            (analysis_id,),
        )

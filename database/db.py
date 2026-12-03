
"""SQLite connection and schema management for Measura."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from config import DATABASE_PATH


@contextmanager
def get_connection(db_path=None):
    """Provide a transactional SQLite connection."""

    path = Path(db_path or DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        str(path),
        timeout=15,
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 15000")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def init_db(db_path=None):
    """Create the database schema when it does not exist."""

    with get_connection(db_path) as connection:
        connection.execute("PRAGMA journal_mode = WAL")

        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,

                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,

                filename TEXT NOT NULL,
                measurement_type TEXT NOT NULL,
                unit TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'uploaded'
                    CHECK (status IN ('uploaded', 'analysed')),

                total_samples INTEGER NOT NULL,
                valid_numeric_samples INTEGER NOT NULL,

                config_json TEXT,
                analysis_json TEXT NOT NULL,
                pipeline_json TEXT,

                report_path TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_analyses_created_at
            ON analyses(created_at DESC);

            CREATE INDEX IF NOT EXISTS idx_analyses_measurement
            ON analyses(measurement_type);
            """
        )


"""
Measura - CSV Import Service

Responsible for reading measurement CSV files
and checking their basic structure.
"""

import csv
from pathlib import Path


REQUIRED_COLUMNS = {"timestamp", "value"}


class CSVImportError(Exception):
    """Raised when a CSV file cannot be imported."""


def load_measurement_csv(
    file_path: str | Path,
) -> list[dict[str, str | None]]:
    """
    Read a measurement CSV file.

    Expected columns:
        timestamp,value

    Values are kept as strings so the original input
    can be inspected later by the validation service.
    """

    path = Path(file_path)

    # Check file extension
    if path.suffix.lower() != ".csv":
        raise CSVImportError("Only CSV files are supported.")

    # Check whether the file exists
    if not path.is_file():
        raise CSVImportError(f"File not found: {path}")

    try:
        with path.open(
            mode="r",
            newline="",
            encoding="utf-8-sig",
        ) as csv_file:

            reader = csv.DictReader(csv_file)

            # Check whether the file contains a header
            if reader.fieldnames is None:
                raise CSVImportError("CSV file is empty.")

            # Normalize header whitespace
            headers = [
                header.strip() if header is not None else ""
                for header in reader.fieldnames
            ]

            # Check for duplicate column names
            if len(headers) != len(set(headers)):
                raise CSVImportError("Duplicate column names found.")

            # Check required columns
            if set(headers) != REQUIRED_COLUMNS:
                raise CSVImportError(
                    "CSV must contain exactly two columns: "
                    "'timestamp' and 'value'."
                )

            reader.fieldnames = headers

            records = []

            # Read measurement records
            for row in reader:

                # Detect rows with additional columns
                if None in row:
                    raise CSVImportError(
                        f"Too many columns in CSV row {reader.line_num}."
                    )

                records.append({
                    "timestamp": row["timestamp"],
                    "value": row["value"],
                })

            return records

    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise CSVImportError(
            f"Could not read CSV file: {error}"
        ) from error

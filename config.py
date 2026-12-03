
"""
Measura application configuration.
"""

import os
import secrets
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent

INSTANCE_FOLDER = PROJECT_ROOT / "instance"
UPLOAD_FOLDER = PROJECT_ROOT / "uploads"
REPORT_FOLDER = PROJECT_ROOT / "reports"

DATABASE_FOLDER = PROJECT_ROOT / "database"
DATABASE_PATH = DATABASE_FOLDER / "measura.sqlite3"

SECRET_KEY_PATH = INSTANCE_FOLDER / "secret_key"


SUPPORTED_MEASUREMENTS = {
    "temperature": {
        "label": "Temperature",
        "unit": "°C",
    },

    "humidity": {
        "label": "Humidity",
        "unit": "%RH",
    },

    "voltage": {
        "label": "Voltage",
        "unit": "V",
    },
}

ALLOWED_EXTENSIONS = {".csv"}

DEFAULT_TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"

MAX_UPLOAD_SIZE = 16 * 1024 * 1024


def get_secret_key():
    """
    Load a secret from the environment or create a persistent
    local secret for Flask sessions.
    """

    environment_secret = os.getenv("MEASURA_SECRET_KEY")

    if environment_secret:
        if len(environment_secret) < 32:
            raise ValueError(
                "MEASURA_SECRET_KEY must contain at least 32 characters."
            )

        return environment_secret

    INSTANCE_FOLDER.mkdir(parents=True, exist_ok=True)

    if SECRET_KEY_PATH.exists():
        return SECRET_KEY_PATH.read_text(
            encoding="utf-8"
        ).strip()

    generated_secret = secrets.token_hex(32)

    try:
        with SECRET_KEY_PATH.open(
            "x",
            encoding="utf-8",
        ) as secret_file:
            secret_file.write(generated_secret)

    except FileExistsError:
        # Another process may have created it simultaneously.
        return SECRET_KEY_PATH.read_text(
            encoding="utf-8"
        ).strip()

    try:
        os.chmod(SECRET_KEY_PATH, 0o600)
    except OSError:
        # Windows does not use POSIX permission semantics.
        pass

    return generated_secret


SECRET_KEY = get_secret_key()


"""
Measura - Application Configuration

Central configuration for paths, supported measurements,
and file handling.
"""

from pathlib import Path


# ==========================================
# 1. PROJECT PATHS
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent

UPLOAD_FOLDER = PROJECT_ROOT / "uploads"
REPORT_FOLDER = PROJECT_ROOT / "reports"

DATABASE_FOLDER = PROJECT_ROOT / "database"
DATABASE_PATH = DATABASE_FOLDER / "measura.sqlite3"


# ==========================================
# 2. SUPPORTED MEASUREMENTS
# ==========================================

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


# ==========================================
# 3. FILE CONFIGURATION
# ==========================================

ALLOWED_EXTENSIONS = {".csv"}


# ==========================================
# 4. TIMESTAMP CONFIGURATION
# ==========================================

DEFAULT_TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"

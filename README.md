
# Measura

Measura is a local browser-based engineering measurement data
analysis tool built with Python, C, Flask, and SQLite. Back in high school I always consume enormous amount of time in analyzing the data from my experiment, but now I have Measura.
This project encourages me to use system to save my time and effort, while at the same time learning a new skills and knowledge. This was also my CS50x Final Project. 

It analyses timestamped CSV measurements and evaluates statistical
changes against a user-selected reference baseline.

## Features

- CSV import and data quality validation
- Temperature, relative humidity, and voltage measurement channels
- Numerical calculations using a C computational engine
- Statistical analysis using Python and SciPy
- Welch's independent two-sample t-test
- Brown-Forsythe variance testing
- Holm-Bonferroni multiple testing correction
- Statistical anomaly detection
- Event grouping and severity classification
- Interactive measurement charts
- SQLite analysis persistence and history
- PDF engineering report generation

## Workflow

1. Select measurement type.
2. Upload timestamped CSV data.
3. Validate measurement records.
4. Select a known-normal reference interval.
5. Configure evaluation window size and significance level.
6. Run statistical anomaly detection.
7. Review measurement charts and detected events.
8. Save results in SQLite and export a PDF report.

## CSV Format

The CSV file must contain exactly two columns:

```csv
timestamp,value
2026-12-03 10:00:00,24.5
2026-12-03 10:01:00,24.7
2026-12-03 10:02:00,24.9
```

Timestamp format:

`%Y-%m-%d %H:%M:%S`

## Technology

| Component | Technology |
|---|---|
| Web interface | HTML, CSS, JavaScript |
| Web framework | Flask |
| Local web server | Waitress |
| Numerical engine | C |
| Python-C integration | ctypes |
| Statistical analysis | SciPy |
| Data persistence | SQLite |
| Interactive charts | Chart.js |
| PDF reporting | ReportLab |
| Testing | pytest |

## Local Setup

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Install requirements:

```bash
python -m pip install -r requirements.txt
```

Ensure the compiled C library exists at:

`core/c_engine/analysis.dll`

If necessary, compile it using a compatible GCC compiler:

```bash
gcc -shared -o core/c_engine/analysis.dll core/c_engine/analysis.c
```

Run the application:

```bash
python run_local.py
```

Open the website:

`http://127.0.0.1:5000`

## Local Storage

- SQLite database: `database/measura.sqlite3`
- Uploaded CSV files: `uploads/`
- Generated PDF reports: `reports/`
- Flask secret: `instance/secret_key`

These files are local runtime data and must not be committed to Git.

## Statistical Limitations

The reference interval is selected by the user and assumed to
represent known-normal operating behaviour.

Welch and Brown-Forsythe tests treat observations as independent
samples. Strong serial correlation can invalidate ordinary
two-sample test p-values.

Statistical severity is not a physical safety diagnosis.

## Project Scope

Measura V1 analyses previously recorded measurements from CSV files.

It does not currently provide live sensor acquisition, machine-learning
diagnosis, or automatic physical safety certification.

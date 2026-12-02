# Measura

Measura is an engineering data analysis tool for checking and analysing recorded measurements stored in CSV files.

The first version will focus on three types of measurements: temperature, relative humidity, and voltage.

## Planned features

- Import timestamped CSV data and check for missing values, invalid entries, duplicate timestamps, and irregular sampling intervals.
- Calculate basic statistics and rate of change, with selected numerical calculations handled by C.
- Compare readings with warning and critical limits set by the user, and group consecutive limit violations into events.
- Plot measurements over time and generate an analysis report.

## Workflow

A typical analysis will follow this path:

```mermaid
flowchart LR
    A[CSV file] --> B[Validate data]
    B --> C[Configure limits]
    C --> D[Analyse measurements]
    D --> E[View chart and events]
    E --> F[Export report]
```

## Technology

| Part | Technology |
|---|---|
| Numerical calculations | C |
| Backend and data handling | Python, Flask |
| C and Python integration | `ctypes` |
| Frontend | HTML, CSS, JavaScript |
| Charts | Chart.js |
| Data storage | SQLite |
| Testing | pytest |

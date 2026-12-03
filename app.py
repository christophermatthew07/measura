
"""
Measura - Local Web Application

Workflow:
Select measurement -> Upload -> Configure
-> Analyse -> Results -> History / PDF Report
"""

import logging
from pathlib import Path
from uuid import uuid4

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

from config import (
    ALLOWED_EXTENSIONS,
    DATABASE_PATH,
    MAX_UPLOAD_SIZE,
    REPORT_FOLDER,
    SECRET_KEY,
    SUPPORTED_MEASUREMENTS,
    UPLOAD_FOLDER,
)

from database.db import init_db
from database.models import (
    get_analysis,
    list_analyses,
    save_analysis,
    save_pipeline,
    save_report_path,
)

from services.report_service import generate_analysis_report


# ==========================================
# 1. APPLICATION CONFIGURATION
# ==========================================

app = Flask(__name__)

app.config.update(
    SECRET_KEY=SECRET_KEY,
    MAX_CONTENT_LENGTH=MAX_UPLOAD_SIZE,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
)

app.config["DATABASE_PATH"] = DATABASE_PATH

logging.basicConfig(level=logging.INFO)

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
REPORT_FOLDER.mkdir(parents=True, exist_ok=True)

init_db(app.config["DATABASE_PATH"])


# ==========================================
# 2. HELPER FUNCTIONS
# ==========================================

def allowed_file(filename):
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def get_current_analysis():
    """Load the active analysis from SQLite."""

    analysis_id = session.get("analysis_id")

    if not analysis_id:
        return None

    return get_analysis(
        analysis_id,
        db_path=app.config["DATABASE_PATH"],
    )


def clear_current_analysis():
    """Clear only the active browser session, not stored history."""

    session.pop("analysis_id", None)
    session.pop("measurement_type", None)


# ==========================================
# 3. SELECT MEASUREMENT TYPE
# ==========================================

@app.route("/", methods=["GET", "POST"])
def index():

    if request.method == "POST":

        measurement_type = request.form.get(
            "measurement_type",
            "",
        ).strip()

        if measurement_type not in SUPPORTED_MEASUREMENTS:
            flash(
                "Please select a valid measurement type.",
                "error",
            )
            return redirect(url_for("index"))

        clear_current_analysis()

        session["measurement_type"] = measurement_type

        return redirect(url_for("upload"))

    return render_template(
        "index.html",
        measurements=SUPPORTED_MEASUREMENTS,
        selected_measurement=session.get("measurement_type"),
    )


# ==========================================
# 4. UPLOAD AND VALIDATE CSV
# ==========================================

@app.route("/upload", methods=["GET", "POST"])
def upload():

    measurement_type = session.get("measurement_type")

    if measurement_type not in SUPPORTED_MEASUREMENTS:
        flash(
            "Select a measurement type first.",
            "error",
        )
        return redirect(url_for("index"))

    measurement_info = SUPPORTED_MEASUREMENTS[measurement_type]

    if request.method == "GET":
        return render_template(
            "upload.html",
            measurement_type=measurement_type,
            measurement_info=measurement_info,
        )

    uploaded_file = request.files.get("file")

    if uploaded_file is None or not uploaded_file.filename:
        flash("Please select a CSV file.", "error")
        return redirect(url_for("upload"))

    if not allowed_file(uploaded_file.filename):
        flash("Only CSV files are supported.", "error")
        return redirect(url_for("upload"))

    safe_filename = secure_filename(uploaded_file.filename)

    if not safe_filename:
        flash("Invalid filename.", "error")
        return redirect(url_for("upload"))

    analysis_id = str(uuid4())

    stored_filename = f"{analysis_id}_{safe_filename}"
    file_path = UPLOAD_FOLDER / stored_filename

    try:
        uploaded_file.save(file_path)

        # Import numerical service only when needed.
        from services.analysis_service import analyze_measurement_csv

        analysis_result = analyze_measurement_csv(file_path)

        if not analysis_result["measurements"]:
            raise ValueError(
                "The CSV file contains no measurement rows."
            )

        save_analysis(
            analysis_id=analysis_id,
            filename=safe_filename,
            measurement_type=measurement_type,
            unit=measurement_info["unit"],
            analysis_result=analysis_result,
            db_path=app.config["DATABASE_PATH"],
        )

        session["analysis_id"] = analysis_id

        return redirect(url_for("configuration"))

    except Exception as error:

        file_path.unlink(missing_ok=True)

        app.logger.exception("CSV analysis failed")

        flash(
            f"Could not analyse CSV: {error}",
            "error",
        )

        return redirect(url_for("upload"))


# ==========================================
# 5. CONFIGURE AND RUN ANALYSIS
# ==========================================

@app.route("/configuration", methods=["GET", "POST"])
def configuration():

    stored = get_current_analysis()

    if stored is None:
        flash("Upload a CSV file first.", "error")
        return redirect(url_for("index"))

    measurements = stored["analysis"]["measurements"]
    total_samples = len(measurements)

    measurement_info = SUPPORTED_MEASUREMENTS[
        stored["measurement_type"]
    ]

    if request.method == "GET":

        return render_template(
            "configuration.html",
            filename=stored["filename"],
            measurement_info=measurement_info,
            total_samples=total_samples,
            data_quality=stored["analysis"]["data_quality"],
        )

    try:
        baseline_start = int(request.form["baseline_start"])
        baseline_end = int(request.form["baseline_end"])
        window_size = int(request.form["window_size"])
        alpha = float(request.form["alpha"])

    except (KeyError, ValueError):
        flash(
            "All configuration fields must contain valid numbers.",
            "error",
        )
        return redirect(url_for("configuration"))

    if not (0 <= baseline_start < baseline_end <= total_samples):
        flash("Invalid baseline interval.", "error")
        return redirect(url_for("configuration"))

    if window_size < 2:
        flash("Window size must be at least 2.", "error")
        return redirect(url_for("configuration"))

    if not (0 < alpha < 1):
        flash("Alpha must be between 0 and 1.", "error")
        return redirect(url_for("configuration"))

    configuration_data = {
        "baseline_start_index": baseline_start,
        "baseline_end_index": baseline_end,
        "window_size": window_size,
        "alpha": alpha,
    }

    try:
        from services.anomaly_pipeline import run_anomaly_pipeline

        pipeline_result = run_anomaly_pipeline(
            stored["analysis"],
            measurement_type=stored["measurement_type"],
            baseline_start_index=baseline_start,
            baseline_end_index=baseline_end,
            window_size=window_size,
            alpha=alpha,
        )

        save_pipeline(
            analysis_id=stored["id"],
            configuration=configuration_data,
            pipeline_result=pipeline_result,
            db_path=app.config["DATABASE_PATH"],
        )

        return redirect(url_for("results"))

    except Exception as error:

        app.logger.exception("Analysis pipeline failed")

        flash(
            f"Analysis pipeline failed: {error}",
            "error",
        )

        return redirect(url_for("configuration"))


# ==========================================
# 6. DISPLAY RESULTS
# ==========================================

@app.route("/results")
def results():

    stored = get_current_analysis()

    if stored is None or stored["pipeline"] is None:
        flash(
            "Run the analysis before viewing results.",
            "error",
        )
        return redirect(url_for("index"))

    analysis = stored["analysis"]
    pipeline = stored["pipeline"]

    measurement_info = SUPPORTED_MEASUREMENTS[
        stored["measurement_type"]
    ]

    return render_template(
        "results.html",
        filename=stored["filename"],
        measurement_info=measurement_info,
        measurement_type=stored["measurement_type"],
        measurements=analysis["measurements"],
        statistics=analysis["statistics"],
        data_quality=analysis["data_quality"],
        rate_of_change=analysis["rate_of_change"],
        baseline=pipeline["baseline"],
        anomaly=pipeline["anomaly_detection"],
        event_result=pipeline["event_detection"],
    )


# ==========================================
# 7. ANALYSIS HISTORY
# ==========================================

@app.route("/history")
def history():

    analyses = list_analyses(
        limit=100,
        db_path=app.config["DATABASE_PATH"],
    )

    return render_template(
        "history.html",
        analyses=analyses,
        measurements=SUPPORTED_MEASUREMENTS,
    )


@app.route("/analysis/<analysis_id>")
def open_analysis(analysis_id):

    stored = get_analysis(
        analysis_id,
        db_path=app.config["DATABASE_PATH"],
    )

    if stored is None:
        abort(404)

    session["analysis_id"] = analysis_id
    session["measurement_type"] = stored["measurement_type"]

    if stored["pipeline"] is None:
        return redirect(url_for("configuration"))

    return redirect(url_for("results"))


# ==========================================
# 8. REPORT PREVIEW
# ==========================================

@app.route("/report")
def report():

    stored = get_current_analysis()

    if stored is None or stored["pipeline"] is None:
        flash(
            "Complete an analysis before opening its report.",
            "error",
        )
        return redirect(url_for("index"))

    return render_template(
        "report.html",
        record=stored,
        analysis=stored["analysis"],
        pipeline=stored["pipeline"],
        measurement_info=SUPPORTED_MEASUREMENTS[
            stored["measurement_type"]
        ],
    )


# ==========================================
# 9. DOWNLOAD PDF REPORT
# ==========================================

@app.route("/report/pdf")
def download_report():

    stored = get_current_analysis()

    if stored is None or stored["pipeline"] is None:
        flash(
            "Complete an analysis before generating a report.",
            "error",
        )
        return redirect(url_for("index"))

    analysis_id = stored["id"]

    report_path = (
        REPORT_FOLDER
        / f"measura_{analysis_id}.pdf"
    )

    try:
        generate_analysis_report(
            stored,
            report_path,
        )

        save_report_path(
            analysis_id,
            report_path,
            db_path=app.config["DATABASE_PATH"],
        )

        return send_file(
            report_path,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"Measura_Report_{analysis_id[:8]}.pdf",
        )

    except Exception:
        app.logger.exception("PDF report generation failed")

        flash(
            "Could not generate the PDF report.",
            "error",
        )

        return redirect(url_for("report"))


# ==========================================
# 10. START NEW ANALYSIS
# ==========================================

@app.route("/reset")
def reset():

    clear_current_analysis()

    return redirect(url_for("index"))


# ==========================================
# 11. ERROR HANDLING
# ==========================================

@app.errorhandler(413)
def file_too_large(_error):

    flash(
        "The uploaded file exceeds the 16 MB limit.",
        "error",
    )

    return redirect(url_for("upload"))


@app.errorhandler(404)
def not_found(_error):
    return (
        render_template(
            "error.html",
            message="The requested analysis was not found.",
        ),
        404,
    )


# ==========================================
# 12. LOCAL SERVER
# ==========================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False,
    )

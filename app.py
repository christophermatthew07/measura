"""
Measura - Flask Application

Workflow:
Select measurement -> Upload CSV -> Validate -> Configure -> Results
"""

from pathlib import Path
from uuid import uuid4

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

from config import (
    ALLOWED_EXTENSIONS,
    REPORT_FOLDER,
    SUPPORTED_MEASUREMENTS,
    UPLOAD_FOLDER,
)


app = Flask(__name__)

app.config["SECRET_KEY"] = "change-this-development-secret"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
REPORT_FOLDER.mkdir(parents=True, exist_ok=True)

# Temporary V1 storage.
# Data is lost when the Flask process restarts.
ANALYSIS_STORE = {}


def allowed_file(filename):
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def get_current_analysis():
    analysis_id = session.get("analysis_id")

    if not analysis_id:
        return None

    return ANALYSIS_STORE.get(analysis_id)


def clear_current_analysis():
    """Remove the current temporary analysis and uploaded file."""

    analysis_id = session.pop("analysis_id", None)

    if analysis_id:
        stored = ANALYSIS_STORE.pop(analysis_id, None)

        if stored:
            stored["file_path"].unlink(missing_ok=True)


# ==========================================
# 1. SELECT MEASUREMENT TYPE
# ==========================================

@app.route("/", methods=["GET", "POST"])
def index():

    if request.method == "POST":

        measurement_type = request.form.get(
            "measurement_type",
            "",
        ).strip()

        if measurement_type not in SUPPORTED_MEASUREMENTS:
            flash("Please select a valid measurement type.", "error")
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
# 2. UPLOAD AND ANALYSE CSV
# ==========================================

@app.route("/upload", methods=["GET", "POST"])
def upload():

    measurement_type = session.get("measurement_type")

    if measurement_type not in SUPPORTED_MEASUREMENTS:
        flash("Select a measurement type first.", "error")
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

    analysis_id = str(uuid4())
    safe_filename = secure_filename(uploaded_file.filename)

    if not safe_filename:
        flash("Invalid filename.", "error")
        return redirect(url_for("upload"))

    stored_filename = f"{analysis_id}_{safe_filename}"
    file_path = UPLOAD_FOLDER / stored_filename

    try:
        uploaded_file.save(file_path)

        from services.analysis_service import analyze_measurement_csv

        analysis_result = analyze_measurement_csv(file_path)

        if not analysis_result["measurements"]:
            raise ValueError(
                "The CSV file contains no measurement rows."
            )

        ANALYSIS_STORE[analysis_id] = {
            "file_path": file_path,
            "filename": safe_filename,
            "measurement_type": measurement_type,
            "analysis": analysis_result,
            "pipeline": None,
        }

        session["analysis_id"] = analysis_id

        return redirect(url_for("configuration"))

    except Exception as error:

        file_path.unlink(missing_ok=True)

        flash(f"Could not analyse CSV: {error}", "error")
        return redirect(url_for("upload"))


# ==========================================
# 3. CONFIGURE STATISTICAL ANALYSIS
# ==========================================

@app.route("/configuration", methods=["GET", "POST"])
def configuration():

    stored = get_current_analysis()

    if stored is None:
        flash("Upload a CSV file first.", "error")
        return redirect(url_for("index"))

    measurements = stored["analysis"]["measurements"]
    total_samples = len(measurements)

    measurement_type = stored["measurement_type"]
    measurement_info = SUPPORTED_MEASUREMENTS[measurement_type]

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
        flash(
            "Baseline indices must define a valid interval.",
            "error",
        )
        return redirect(url_for("configuration"))

    if window_size < 2:
        flash("Window size must be at least 2.", "error")
        return redirect(url_for("configuration"))

    if not (0 < alpha < 1):
        flash("Alpha must be between 0 and 1.", "error")
        return redirect(url_for("configuration"))

    try:
        from services.anomaly_pipeline import run_anomaly_pipeline

        pipeline_result = run_anomaly_pipeline(
            stored["analysis"],
            measurement_type=measurement_type,
            baseline_start_index=baseline_start,
            baseline_end_index=baseline_end,
            window_size=window_size,
            alpha=alpha,
        )

        stored["pipeline"] = pipeline_result

        return redirect(url_for("results"))

    except Exception as error:
        flash(f"Analysis pipeline failed: {error}", "error")
        return redirect(url_for("configuration"))


# ==========================================
# 4. DISPLAY RESULTS
# ==========================================

@app.route("/results")
def results():

    stored = get_current_analysis()

    if stored is None or stored.get("pipeline") is None:
        flash("Run the analysis before viewing results.", "error")
        return redirect(url_for("index"))

    analysis = stored["analysis"]
    pipeline = stored["pipeline"]

    measurement_type = stored["measurement_type"]
    measurement_info = SUPPORTED_MEASUREMENTS[measurement_type]

    return render_template(
        "results.html",
        filename=stored["filename"],
        measurement_info=measurement_info,
        measurement_type=measurement_type,
        measurements=analysis["measurements"],
        statistics=analysis["statistics"],
        data_quality=analysis["data_quality"],
        rate_of_change=analysis["rate_of_change"],
        baseline=pipeline["baseline"],
        anomaly=pipeline["anomaly_detection"],
        event_result=pipeline["event_detection"],
    )


# ==========================================
# 5. RESET ANALYSIS
# ==========================================

@app.route("/reset")
def reset():

    clear_current_analysis()
    session.pop("measurement_type", None)

    return redirect(url_for("index"))


# ==========================================
# 6. ERROR HANDLING
# ==========================================

@app.errorhandler(413)
def file_too_large(_error):

    flash(
        "The uploaded file exceeds the 16 MB limit.",
        "error",
    )

    return redirect(url_for("upload"))


if __name__ == "__main__":
    app.run(debug=True)
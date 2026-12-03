
"""Generate reproducible PDF engineering reports for Measura."""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NAVY = colors.HexColor("#172538")
BLUE = colors.HexColor("#1769AA")
LIGHT_BLUE = colors.HexColor("#EAF3FB")
LIGHT_GREY = colors.HexColor("#F3F6FA")
BORDER = colors.HexColor("#E2E8F0")
GREEN = colors.HexColor("#15803D")
AMBER = colors.HexColor("#B7791F")
RED = colors.HexColor("#C2413B")


def _format(value, digits=4):
    if value is None:
        return "N/A"

    if isinstance(value, float):
        return f"{value:.{digits}f}"

    return str(value)


def _paragraph(value, style):
    safe_text = escape(str(value if value is not None else "N/A"))
    return Paragraph(safe_text, style)


class MeasurementChart(Flowable):
    """Draw a compact measurement time-series chart in the PDF."""

    def __init__(self, measurements, baseline):
        super().__init__()

        self.measurements = measurements
        self.baseline = baseline or {}
        self.height = 195
        self.width = 450

    def wrap(self, available_width, available_height):
        self.width = available_width
        return self.width, self.height

    def draw(self):
        canvas = self.canv

        valid_points = []

        for index, record in enumerate(self.measurements):
            value = record.get("value")

            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
            ):
                valid_points.append((index, float(value)))

        if len(valid_points) < 2:
            canvas.setFillColor(colors.grey)
            canvas.setFont("Helvetica", 9)
            canvas.drawString(
                10,
                90,
                "Not enough valid measurements to draw a chart.",
            )
            return

        all_values = [value for _, value in valid_points]

        minimum = min(all_values)
        maximum = max(all_values)

        if minimum == maximum:
            padding = max(abs(minimum) * 0.05, 1.0)
        else:
            padding = (maximum - minimum) * 0.10

        y_min = minimum - padding
        y_max = maximum + padding

        left = 45
        right = self.width - 15
        bottom = 35
        top = 165

        plot_width = right - left
        plot_height = top - bottom

        sample_max = max(
            len(self.measurements) - 1,
            1,
        )

        def x_position(index):
            return left + (index / sample_max) * plot_width

        def y_position(value):
            return bottom + (
                (value - y_min) / (y_max - y_min)
            ) * plot_height

        # Background
        canvas.setFillColor(colors.white)
        canvas.rect(
            left,
            bottom,
            plot_width,
            plot_height,
            fill=1,
            stroke=0,
        )

        # Highlight baseline interval.
        baseline_end = self.baseline.get("end_index")

        if isinstance(baseline_end, int) and baseline_end > 0:
            baseline_x = x_position(
                min(baseline_end - 1, sample_max)
            )

            canvas.setFillColor(LIGHT_BLUE)
            canvas.rect(
                left,
                bottom,
                max(0, baseline_x - left),
                plot_height,
                fill=1,
                stroke=0,
            )

        # Grid lines and y labels.
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.5)
        canvas.setFont("Helvetica", 7)

        for step in range(5):
            ratio = step / 4
            y = bottom + ratio * plot_height
            value = y_min + ratio * (y_max - y_min)

            canvas.line(left, y, right, y)

            canvas.setFillColor(colors.HexColor("#64748B"))
            canvas.drawRightString(
                left - 7,
                y - 2,
                f"{value:.2f}",
            )

        # Axes.
        canvas.setStrokeColor(NAVY)
        canvas.setLineWidth(0.8)

        canvas.line(left, bottom, left, top)
        canvas.line(left, bottom, right, bottom)

        # Measurement line. Invalid rows break the line.
        previous_point = None

        canvas.setStrokeColor(BLUE)
        canvas.setLineWidth(1.7)

        for index in range(len(self.measurements)):
            value = self.measurements[index].get("value")

            if not isinstance(value, (int, float)):
                previous_point = None
                continue

            current_point = (
                x_position(index),
                y_position(float(value)),
            )

            if previous_point is not None:
                canvas.line(
                    previous_point[0],
                    previous_point[1],
                    current_point[0],
                    current_point[1],
                )

            previous_point = current_point

        # Baseline boundary.
        if isinstance(baseline_end, int) and 0 < baseline_end < len(self.measurements):
            boundary_x = x_position(baseline_end)

            canvas.saveState()
            canvas.setStrokeColor(AMBER)
            canvas.setDash(3, 3)
            canvas.line(
                boundary_x,
                bottom,
                boundary_x,
                top,
            )
            canvas.restoreState()

        # Axis labels.
        canvas.setFillColor(NAVY)
        canvas.setFont("Helvetica-Bold", 8)

        canvas.drawString(left, 15, "Sample index")
        canvas.drawRightString(right, 15, str(sample_max))

        canvas.saveState()
        canvas.translate(9, bottom + plot_height / 2)
        canvas.rotate(90)
        canvas.drawCentredString(
            0,
            0,
            "Measurement value",
        )
        canvas.restoreState()


def generate_analysis_report(analysis_record, output_path):
    """Create a complete PDF report and save it locally."""

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    analysis = analysis_record["analysis"]
    pipeline = analysis_record["pipeline"]

    if pipeline is None:
        raise ValueError(
            "Statistical analysis must be completed before reporting."
        )

    measurements = analysis.get("measurements", [])
    statistics = analysis.get("statistics", {})
    data_quality = analysis.get("data_quality", {})

    baseline = pipeline.get("baseline", {})
    anomaly = pipeline.get("anomaly_detection", {})
    events_result = pipeline.get("event_detection", {})

    settings = anomaly.get("settings", {})
    evaluations = anomaly.get("evaluations", [])
    events = events_result.get("events", [])

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="MeasuraTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=23,
            leading=28,
            textColor=NAVY,
            alignment=TA_CENTER,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="MeasuraSubtitle",
            parent=styles["Normal"],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#64748B"),
            alignment=TA_CENTER,
            spaceAfter=20,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=NAVY,
            spaceBefore=15,
            spaceAfter=8,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SmallCell",
            parent=styles["Normal"],
            fontSize=7.5,
            leading=10,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SmallNote",
            parent=styles["Normal"],
            fontSize=8,
            leading=12,
            textColor=colors.HexColor("#64748B"),
        )
    )

    def make_table(data, widths=None):
        table = Table(
            data,
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT",
            splitByRow=1,
        )

        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("TEXTCOLOR", (0, 1), (-1, -1), NAVY),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                    colors.white,
                    LIGHT_GREY,
                ]),
            ])
        )

        return table

    def footer(canvas, document):
        canvas.saveState()

        canvas.setStrokeColor(BORDER)
        canvas.line(
            18 * mm,
            15 * mm,
            A4[0] - 18 * mm,
            15 * mm,
        )

        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#64748B"))

        canvas.drawString(
            18 * mm,
            10 * mm,
            "MEASURA | Engineering Measurement Data Analyzer",
        )

        canvas.drawRightString(
            A4[0] - 18 * mm,
            10 * mm,
            f"Page {document.page}",
        )

        canvas.restoreState()

    story = []

    # -------------------------------------------------
    # Title and metadata
    # -------------------------------------------------

    story.append(Paragraph("MEASURA", styles["MeasuraTitle"]))

    story.append(
        Paragraph(
            "Engineering Measurement Analysis Report",
            styles["MeasuraSubtitle"],
        )
    )

    measurement_type = analysis_record.get("measurement_type", "")
    filename = analysis_record.get("filename", "")
    unit = analysis_record.get("unit", "")

    metadata = [
        ["Source file", filename],
        ["Measurement", measurement_type.title()],
        ["Unit", unit],
        ["Analysis ID", analysis_record.get("id", "N/A")],
        ["Created", analysis_record.get("created_at", "N/A")],
        ["Number of samples", str(len(measurements))],
    ]

    story.append(
        make_table(
            [["PROPERTY", "VALUE"]] + [
                [_paragraph(k, styles["SmallCell"]),
                 _paragraph(v, styles["SmallCell"])]
                for k, v in metadata
            ],
            widths=[45 * mm, 125 * mm],
        )
    )

    # -------------------------------------------------
    # Statistics
    # -------------------------------------------------

    story.append(
        Paragraph("1. Descriptive Statistics", styles["SectionHeading"])
    )

    stat_rows = [
        ["PARAMETER", "RESULT"],
        ["Valid numeric samples", statistics.get("valid_numeric_samples", 0)],
        ["Mean", _format(statistics.get("mean"))],
        ["Median", _format(statistics.get("median"))],
        ["Minimum", _format(statistics.get("minimum"))],
        ["Maximum", _format(statistics.get("maximum"))],
        ["Range", _format(statistics.get("range"))],
        [
            "Sample standard deviation",
            _format(statistics.get("sample_standard_deviation")),
        ],
        [
            "Maximum absolute rate of change",
            _format(statistics.get("maximum_absolute_rate_of_change")),
        ],
    ]

    story.append(
        make_table(
            [
                [_paragraph(cell, styles["SmallCell"]) for cell in row]
                for row in stat_rows
            ],
            widths=[85 * mm, 85 * mm],
        )
    )

    # -------------------------------------------------
    # Measurement chart
    # -------------------------------------------------

    story.append(
        Paragraph("2. Measurement Profile", styles["SectionHeading"])
    )

    story.append(
        Paragraph(
            "The shaded region represents the selected reference baseline. "
            "The vertical dashed line marks the start of evaluation.",
            styles["SmallNote"],
        )
    )

    story.append(Spacer(1, 8))
    story.append(MeasurementChart(measurements, baseline))

    # -------------------------------------------------
    # Data quality
    # -------------------------------------------------

    story.append(
        Paragraph("3. Data Quality", styles["SectionHeading"])
    )

    quality_rows = [
        ["QUALITY INDICATOR", "COUNT"],
        ["Total rows", data_quality.get("total_rows", 0)],
        ["Rows with issues", data_quality.get("rows_with_issues", 0)],
    ]

    for code, count in (data_quality.get("summary") or {}).items():
        quality_rows.append([code.replace("_", " ").title(), count])

    story.append(
        make_table(
            [
                [_paragraph(cell, styles["SmallCell"]) for cell in row]
                for row in quality_rows
            ],
            widths=[120 * mm, 50 * mm],
        )
    )

    issues = data_quality.get("issues", [])

    if issues:
        story.append(Spacer(1, 8))
        story.append(
            Paragraph(
                f"Detailed validation issues: {len(issues)} issue(s) "
                "were detected. Consult the original CSV and Measura "
                "results for row-level details.",
                styles["SmallNote"],
            )
        )
    else:
        story.append(
            Paragraph(
                "No data quality issues were reported.",
                styles["SmallNote"],
            )
        )

    # -------------------------------------------------
    # Baseline and statistical settings
    # -------------------------------------------------

    story.append(
        Paragraph("4. Reference Baseline", styles["SectionHeading"])
    )

    baseline_rows = [
        ["PARAMETER", "VALUE"],
        ["Baseline method", baseline.get("method", "N/A")],
        ["Start index", baseline.get("start_index", "N/A")],
        ["End index (exclusive)", baseline.get("end_index", "N/A")],
        ["Sample count", baseline.get("sample_count", "N/A")],
        ["Mean", _format(baseline.get("mean"))],
        [
            "Sample standard deviation",
            _format(baseline.get("standard_deviation")),
        ],
        ["Start timestamp", baseline.get("start_timestamp", "N/A")],
        ["End timestamp", baseline.get("end_timestamp", "N/A")],
        ["Evaluation window size", settings.get("window_size", "N/A")],
        ["Significance level (alpha)", settings.get("alpha", "N/A")],
        [
            "Multiple testing correction",
            settings.get("multiple_testing_correction", "N/A"),
        ],
    ]

    story.append(
        make_table(
            [
                [_paragraph(cell, styles["SmallCell"]) for cell in row]
                for row in baseline_rows
            ],
            widths=[80 * mm, 90 * mm],
        )
    )

    # -------------------------------------------------
    # Anomaly detection
    # -------------------------------------------------

    story.append(
        Paragraph("5. Statistical Anomaly Detection", styles["SectionHeading"])
    )

    story.append(
        Paragraph(
            f"Method: {escape(str(anomaly.get('method', 'N/A')))}",
            styles["SmallCell"],
        )
    )

    summary = anomaly.get("summary", {})

    summary_rows = [
        ["STATUS", "WINDOW COUNT"],
        ["Normal", summary.get("normal", 0)],
        ["Warning", summary.get("warning", 0)],
        ["Critical", summary.get("critical", 0)],
        ["Skipped", summary.get("skipped", 0)],
    ]

    story.append(
        make_table(
            [
                [_paragraph(cell, styles["SmallCell"]) for cell in row]
                for row in summary_rows
            ],
            widths=[85 * mm, 85 * mm],
        )
    )

    story.append(Spacer(1, 10))

    evaluation_rows = [[
        "WINDOW",
        "ROWS",
        "MEAN DIFF.",
        "MEAN P",
        "VARIANCE P",
        "STATUS",
    ]]

    for item in evaluations:
        evaluation_rows.append([
            _format(item.get("window_number"), 0),
            f"{item.get('start_row', 'N/A')}–{item.get('end_row', 'N/A')}",
            _format(item.get("mean_difference")),
            _format(item.get("mean_p_value_adjusted")),
            _format(item.get("variability_p_value_adjusted")),
            str(item.get("status", "N/A")).title(),
        ])

    story.append(
        make_table(
            [
                [_paragraph(cell, styles["SmallCell"]) for cell in row]
                for row in evaluation_rows
            ],
            widths=[
                17 * mm,
                23 * mm,
                30 * mm,
                27 * mm,
                35 * mm,
                38 * mm,
            ],
        )
    )

    # -------------------------------------------------
    # Detected events
    # -------------------------------------------------

    story.append(
        Paragraph("6. Detected Events", styles["SectionHeading"])
    )

    event_rows = [[
        "EVENT",
        "TYPE",
        "SEVERITY",
        "START",
        "END",
        "WINDOWS",
    ]]

    for event in events:
        event_rows.append([
            event.get("event_id", "N/A"),
            event.get("event_type", "N/A"),
            event.get("severity", "N/A").title(),
            event.get("start_timestamp", "N/A"),
            event.get("end_timestamp", "N/A"),
            event.get("window_count", 0),
        ])

    if not events:
        event_rows.append([
            "No events",
            "-",
            "-",
            "-",
            "-",
            0,
        ])

    story.append(
        make_table(
            [
                [_paragraph(cell, styles["SmallCell"]) for cell in row]
                for row in event_rows
            ],
            widths=[
                23 * mm,
                31 * mm,
                22 * mm,
                36 * mm,
                36 * mm,
                22 * mm,
            ],
        )
    )

    # -------------------------------------------------
    # Methodology and limitations
    # -------------------------------------------------

    story.append(
        Paragraph("7. Methodology and Limitations", styles["SectionHeading"])
    )

    assumptions = anomaly.get("assumptions", [])

    methodology = [
        "Mean changes are evaluated using Welch's independent two-sample t-test.",
        "Variance changes are evaluated using the Brown-Forsythe test.",
        "Holm-Bonferroni correction is applied to the family of statistical tests.",
        "The reference interval is selected by the user and is assumed to represent known-normal behaviour.",
    ]

    for item in methodology:
        story.append(
            Paragraph(
                "• " + escape(item),
                styles["SmallNote"],
            )
        )

    if assumptions:
        story.append(Spacer(1, 5))
        story.append(
            Paragraph(
                "Model assumptions recorded during analysis:",
                styles["SmallNote"],
            )
        )

        for item in assumptions:
            story.append(
                Paragraph(
                    "• " + escape(str(item)),
                    styles["SmallNote"],
                )
            )

    story.append(Spacer(1, 8))

    story.append(
        Paragraph(
            "<b>Interpretation:</b> Statistical severity is not a physical "
            "safety diagnosis. Results depend on the selected reference "
            "interval, sampling process, window size, significance level, "
            "and statistical assumptions.",
            styles["SmallNote"],
        )
    )

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title="Measura Engineering Measurement Report",
        author="Measura",
    )

    document.build(
        story,
        onFirstPage=footer,
        onLaterPages=footer,
    )

    return output_path

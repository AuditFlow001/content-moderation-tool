# AUD-26: PDF audit report generator using ReportLab.
# Reads from audit_reports table, produces a formatted compliance PDF.

from __future__ import annotations

import io
import json
import os
from datetime import datetime, timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, Image
)

from reporting.audit_pipeline import generate_weekly_report, generate_monthly_report
from repository.audit_reports import (
    fetch_report_by_id, fetch_latest_reports, update_pdf_path,
    fetch_daily_flag_volume, fetch_top_risk_users,
)

PDF_OUTPUT_DIR = os.environ.get("PDF_OUTPUT_DIR", "reports/pdf")


def _ensure_output_dir() -> str:
    os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)
    return PDF_OUTPUT_DIR


def _report_filename(report: dict) -> str:
    period = f"{report['period_start']}_{report['period_end']}"
    rtype  = report["report_type"]
    return os.path.join(PDF_OUTPUT_DIR, f"auditflow_{rtype}_{period}.pdf")


CHART_FIGSIZE = (7, 2.8)  # inches; width:height ratio is reused when embedding


def _flag_volume_png(report: dict) -> io.BytesIO | None:
    """Renders the daily FLAGGED/REVIEW volume for the report period as a PNG, or None if no data."""
    rows = fetch_daily_flag_volume(report["period_start"], report["period_end"])
    if not rows:
        return None

    by_day = {r[0]: (r[1], r[2]) for r in rows}
    days, d = [], report["period_start"]
    while d <= report["period_end"]:  # fill days with no activity so the line is continuous
        days.append(d)
        d += timedelta(days=1)

    # Figure (not pyplot) keeps this free of global state and GUI backends
    from matplotlib.figure import Figure
    fig = Figure(figsize=CHART_FIGSIZE, dpi=150)
    ax = fig.subplots()
    ax.plot(days, [by_day.get(x, (0, 0))[0] for x in days], color="#d62728", marker="o", label="Flagged")
    ax.plot(days, [by_day.get(x, (0, 0))[1] for x in days], color="#ff9f1c", marker="o", label="Review")
    ax.set_ylabel("Items")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False)
    fig.autofmt_xdate()
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    buf.seek(0)
    return buf


def _build_pdf(report: dict, out) -> None:
    """Renders the report to `out` (a file path or file-like object)."""
    doc    = SimpleDocTemplate(out, pagesize=A4,
                               topMargin=2*cm, bottomMargin=2*cm,
                               leftMargin=2*cm, rightMargin=2*cm)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "Title",
        parent=styles["Title"],
        fontSize=20,
        textColor=colors.HexColor("#1a1a2e"),
        spaceAfter=6,
    )
    heading_style = ParagraphStyle(
        "Heading2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#16213e"),
        spaceBefore=12,
        spaceAfter=4,
    )
    body_style = styles["BodyText"]
    body_style.fontSize = 10

    elements = []

    # ── Header ────────────────────────────────────────────────────────────────
    report_type = report["report_type"].capitalize()
    elements.append(Paragraph(f"AuditFlow {report_type} Compliance Report", title_style))
    elements.append(Paragraph(
        f"Period: {report['period_start']} → {report['period_end']}",
        styles["Normal"]
    ))
    elements.append(Paragraph(
        f"Generated: {report['generated_at']} by {report['generated_by']}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 0.4*cm))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cccccc")))
    elements.append(Spacer(1, 0.4*cm))

    # ── Summary statistics ────────────────────────────────────────────────────
    elements.append(Paragraph("Summary Statistics", heading_style))

    summary_data = [
        ["Metric", "Value"],
        ["Total Content Processed",   f"{report.get('total_content', 0):,}"],
        ["Flagged",                   f"{report.get('total_flagged', 0):,}"],
        ["Under Review",              f"{report.get('total_reviewed', 0):,}"],
        ["Safe",                      f"{report.get('total_safe', 0):,}"],
        ["Flag Rate",                 f"{report.get('flag_rate_pct', 0.0):.2f}%"],
        ["High Risk Users",           str(report.get("high_risk_users", 0))],
    ]

    summary_table = Table(summary_data, colWidths=[9*cm, 7*cm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND",     (0, 0), (-1, 0), colors.HexColor("#16213e")),
        ("TEXTCOLOR",      (0, 0), (-1, 0), colors.white),
        ("FONTNAME",       (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",       (0, 0), (-1, -1), 10),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
        ("GRID",           (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("LEFTPADDING",    (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",   (0, 0), (-1, -1), 8),
        ("TOPPADDING",     (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING",  (0, 0), (-1, -1), 5),
    ]))
    elements.append(summary_table)

    # ── Flag volume chart ─────────────────────────────────────────────────────
    elements.append(Spacer(1, 0.4*cm))
    elements.append(Paragraph("Flag Volume Over Time", heading_style))
    chart_png = _flag_volume_png(report)
    if chart_png:
        width = 16*cm
        elements.append(Image(chart_png, width=width, height=width * CHART_FIGSIZE[1] / CHART_FIGSIZE[0]))
    else:
        elements.append(Paragraph("No content was processed in this period.", body_style))

    # ── Top categories ────────────────────────────────────────────────────────
    elements.append(Spacer(1, 0.4*cm))
    elements.append(Paragraph("Top Flagged Categories", heading_style))

    raw_cats = report.get("top_categories")
    top_cats = json.loads(raw_cats) if isinstance(raw_cats, str) else (raw_cats or [])

    if top_cats:
        cat_data = [["Category", "Flag Count"]]
        for item in top_cats:
            cat_data.append([item.get("category", "—"), str(item.get("flag_count", 0))])

        cat_table = Table(cat_data, colWidths=[9*cm, 7*cm])
        cat_table.setStyle(TableStyle([
            ("BACKGROUND",     (0, 0), (-1, 0), colors.HexColor("#0f3460")),
            ("TEXTCOLOR",      (0, 0), (-1, 0), colors.white),
            ("FONTNAME",       (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",       (0, 0), (-1, -1), 10),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
            ("GRID",           (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
            ("LEFTPADDING",    (0, 0), (-1, -1), 8),
            ("RIGHTPADDING",   (0, 0), (-1, -1), 8),
            ("TOPPADDING",     (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING",  (0, 0), (-1, -1), 5),
        ]))
        elements.append(cat_table)
    else:
        elements.append(Paragraph("No flagged categories recorded for this period.", body_style))

    # ── Top at-risk users ─────────────────────────────────────────────────────
    elements.append(Spacer(1, 0.4*cm))
    elements.append(Paragraph("Top At-Risk Users", heading_style))
    risk_users = fetch_top_risk_users(limit=10)

    if risk_users:
        user_data = [["User", "Risk Band", "Total Flags", "Flags (7d)", "Top Category"]]
        for u in risk_users:
            user_data.append([
                u["uploader_id"], u["risk_band"], str(u["total_flags"]),
                str(u["flags_last_7d"]), u["most_common_category"] or "—",
            ])

        user_table = Table(user_data, colWidths=[4.2*cm, 2.8*cm, 2.8*cm, 2.6*cm, 3.6*cm])
        user_table.setStyle(TableStyle([
            ("BACKGROUND",     (0, 0), (-1, 0), colors.HexColor("#533483")),
            ("TEXTCOLOR",      (0, 0), (-1, 0), colors.white),
            ("FONTNAME",       (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",       (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
            ("GRID",           (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
            ("LEFTPADDING",    (0, 0), (-1, -1), 6),
            ("RIGHTPADDING",   (0, 0), (-1, -1), 6),
            ("TOPPADDING",     (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING",  (0, 0), (-1, -1), 4),
        ]))
        elements.append(user_table)
        elements.append(Paragraph(
            "Current risk scores (latest scoring run), not limited to the report period.",
            ParagraphStyle("note", parent=styles["Normal"], fontSize=8, textColor=colors.grey),
        ))
    else:
        elements.append(Paragraph("No user risk scores available.", body_style))

    # ── Footer ────────────────────────────────────────────────────────────────
    elements.append(Spacer(1, 1*cm))
    elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc")))
    elements.append(Spacer(1, 0.2*cm))
    elements.append(Paragraph(
        f"AuditFlow — Automated Compliance Report | Report ID: {report['id']}",
        ParagraphStyle("footer", parent=styles["Normal"], fontSize=8,
                       textColor=colors.grey)
    ))

    doc.build(elements)


def generate_pdf(report_id: int) -> str:
    """
    Generates a PDF for the audit report with the given ID.
    Returns the file path of the generated PDF.
    """
    report = fetch_report_by_id(report_id)
    if not report:
        raise ValueError(f"No audit report found with id={report_id}")

    _ensure_output_dir()
    filepath = _report_filename(report)
    _build_pdf(report, filepath)
    print(f"[AuditFlow PDF] Report generated → {filepath}")
    return filepath


def generate_manual_pdf(report_type: str) -> tuple[int, str, bytes]:
    """
    On-demand generation (dashboard): inserts a `manual` audit_reports row for the
    current week/month, renders the PDF, and records its path.
    Returns (report_id, filename, pdf_bytes).
    """
    if report_type == "weekly":
        report_id = generate_weekly_report(generated_by="manual")
    elif report_type == "monthly":
        report_id = generate_monthly_report(generated_by="manual")
    else:
        raise ValueError(f"Unknown report_type: {report_type!r}")

    filepath = generate_pdf(report_id)
    update_pdf_path(report_id, filepath)
    with open(filepath, "rb") as f:
        return report_id, os.path.basename(filepath), f.read()


def generate_latest_pdf() -> str:
    """Generates a PDF for the most recently inserted audit report."""
    reports = fetch_latest_reports(limit=1)
    if not reports:
        raise RuntimeError("No audit reports in the database. Run the report pipeline first.")
    return generate_pdf(reports[0]["id"])


if __name__ == "__main__":
    path = generate_latest_pdf()
    print(f"PDF saved to: {path}")

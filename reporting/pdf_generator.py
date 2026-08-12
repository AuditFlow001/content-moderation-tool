# AUD-26: PDF audit report generator using ReportLab.
# Reads from audit_reports table, produces a formatted compliance PDF.

from __future__ import annotations

import json
import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)

from repository.audit_reports import fetch_report_by_id, fetch_latest_reports, update_pdf_path

PDF_OUTPUT_DIR = os.environ.get("PDF_OUTPUT_DIR", "reports/pdf")


def _ensure_output_dir() -> str:
    os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)
    return PDF_OUTPUT_DIR


def _report_filename(report: dict) -> str:
    period = f"{report['period_start']}_{report['period_end']}"
    rtype  = report["report_type"]
    return os.path.join(PDF_OUTPUT_DIR, f"auditflow_{rtype}_{period}.pdf")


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

    doc    = SimpleDocTemplate(filepath, pagesize=A4,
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
    print(f"[AuditFlow PDF] Report generated → {filepath}")
    return filepath


def generate_latest_pdf() -> str:
    """Generates a PDF for the most recently inserted audit report."""
    reports = fetch_latest_reports(limit=1)
    if not reports:
        raise RuntimeError("No audit reports in the database. Run the report pipeline first.")
    return generate_pdf(reports[0]["id"])


if __name__ == "__main__":
    path = generate_latest_pdf()
    print(f"PDF saved to: {path}")

from __future__ import annotations

import json
import psycopg2.extras
from datetime import datetime

from repository.db import get_connection


# ── Stats computation ─────────────────────────────────────────────────────────

def compute_period_stats(cur, period_start: datetime, period_end: datetime) -> dict:
    """
    Reads content_events and user_risk_scores for a given period
    and computes summary stats for the audit report.
    """
    cur.execute("""
        SELECT
            COUNT(*)                                          AS total_content,
            COUNT(*) FILTER (WHERE verdict = 'FLAGGED')      AS total_flagged,
            COUNT(*) FILTER (WHERE verdict = 'REVIEW')       AS total_reviewed,
            COUNT(*) FILTER (WHERE verdict = 'SAFE')         AS total_safe
        FROM content_events
        WHERE uploaded_at BETWEEN %s AND %s;
    """, (period_start, period_end))

    row = cur.fetchone()
    total_content  = row[0] or 0
    total_flagged  = row[1] or 0
    total_reviewed = row[2] or 0
    total_safe     = row[3] or 0

    flag_rate_pct = round(
        (total_flagged / total_content * 100) if total_content > 0 else 0.0,
        2
    )

    cur.execute("""
        SELECT category, COUNT(*) AS flag_count
        FROM content_events
        WHERE uploaded_at BETWEEN %s AND %s
          AND verdict = 'FLAGGED'
        GROUP BY category
        ORDER BY flag_count DESC
        LIMIT 3;
    """, (period_start, period_end))

    top_categories = [
        {"category": r[0], "flag_count": r[1]}
        for r in cur.fetchall()
    ]

    cur.execute("""
        SELECT COUNT(*)
        FROM user_risk_scores
        WHERE risk_band = 'HIGH'
          AND run_date BETWEEN %s AND %s;
    """, (period_start.date(), period_end.date()))

    high_risk_users = cur.fetchone()[0] or 0

    return {
        "total_content":   total_content,
        "total_flagged":   total_flagged,
        "total_reviewed":  total_reviewed,
        "total_safe":      total_safe,
        "flag_rate_pct":   flag_rate_pct,
        "top_categories":  json.dumps(top_categories),
        "high_risk_users": high_risk_users,
    }


# ── Writes ────────────────────────────────────────────────────────────────────

def insert_audit_report(
    report_type: str,
    period_start: datetime,
    period_end: datetime,
    pdf_path: str = None,
    generated_by: str = "scheduler"
) -> int:
    """
    Computes stats for the given period and inserts one row into audit_reports.

    Returns the id of the inserted report row.
    """
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                stats = compute_period_stats(cur, period_start, period_end)

                print(f"[AuditFlow] Report stats for "
                      f"{period_start.date()} → {period_end.date()}:")
                for k, v in stats.items():
                    print(f"  {k}: {v}")

                cur.execute("""
                    INSERT INTO audit_reports (
                        report_type, period_start, period_end,
                        total_content, total_flagged, total_reviewed,
                        total_safe, flag_rate_pct, top_categories,
                        high_risk_users, pdf_path, generated_by
                    )
                    VALUES (
                        %(report_type)s, %(period_start)s, %(period_end)s,
                        %(total_content)s, %(total_flagged)s, %(total_reviewed)s,
                        %(total_safe)s, %(flag_rate_pct)s, %(top_categories)s,
                        %(high_risk_users)s, %(pdf_path)s, %(generated_by)s
                    )
                    RETURNING id;
                """, {
                    "report_type":    report_type,
                    "period_start":   period_start.date(),
                    "period_end":     period_end.date(),
                    "pdf_path":       pdf_path,
                    "generated_by":   generated_by,
                    **stats
                })

                report_id = cur.fetchone()[0]

        print(f"[AuditFlow] audit_reports insert → id={report_id} "
              f"({report_type}: {period_start.date()} → {period_end.date()})")
        return report_id

    finally:
        conn.close()


def update_pdf_path(report_id: int, pdf_path: str) -> None:
    """Updates the pdf_path column in audit_reports after PDF generation."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE audit_reports SET pdf_path = %s WHERE id = %s;",
                    (pdf_path, report_id)
                )
    finally:
        conn.close()


# ── Reads ─────────────────────────────────────────────────────────────────────

def fetch_latest_reports(limit: int = 5) -> list[dict]:
    """Fetches the most recent audit reports."""
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT * FROM audit_reports
                ORDER BY generated_at DESC
                LIMIT %s;
            """, (limit,))
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def fetch_report_by_id(report_id: int) -> dict | None:
    """Fetches a single report by ID."""
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM audit_reports WHERE id = %s;", (report_id,))
            row = cur.fetchone()
            return dict(row) if row else None
    finally:
        conn.close()


def fetch_daily_flag_volume(period_start, period_end) -> list[tuple]:
    """Per-day (day, flagged, review) counts for a report period; both dates inclusive."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT uploaded_at::DATE AS day,
                       COUNT(*) FILTER (WHERE verdict = 'FLAGGED') AS flagged,
                       COUNT(*) FILTER (WHERE verdict = 'REVIEW')  AS review
                FROM content_events
                WHERE uploaded_at::DATE BETWEEN %s AND %s
                GROUP BY 1
                ORDER BY 1;
            """, (period_start, period_end))
            return cur.fetchall()
    finally:
        conn.close()


def fetch_top_risk_users(limit: int = 10) -> list[dict]:
    """Highest-risk users from user_risk_scores (HIGH band first, then by total flags)."""
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT uploader_id, risk_band, total_flags, flags_last_7d, most_common_category
                FROM user_risk_scores
                ORDER BY CASE risk_band WHEN 'HIGH' THEN 0 WHEN 'MEDIUM' THEN 1 ELSE 2 END,
                         total_flags DESC
                LIMIT %s;
            """, (limit,))
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

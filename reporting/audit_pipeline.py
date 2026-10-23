# AUD-20: Audit report pipeline — computes period stats and inserts into audit_reports.

from __future__ import annotations

from datetime import datetime, timezone, timedelta

from dateutil.relativedelta import relativedelta

from repository.audit_reports import insert_audit_report


def generate_weekly_report(reference_date: datetime = None, generated_by: str = "scheduler") -> int:
    """
    Generates a weekly report for the 7-day window ending on reference_date
    (defaults to now). Returns the inserted report id.
    """
    if reference_date is None:
        reference_date = datetime.now(timezone.utc)

    period_end   = reference_date.replace(hour=23, minute=59, second=59, microsecond=0)
    period_start = (period_end - timedelta(days=7)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    print(f"\n[AuditFlow] Generating WEEKLY report...")
    return insert_audit_report(
        report_type="weekly",
        period_start=period_start,
        period_end=period_end,
        generated_by=generated_by
    )


def generate_monthly_report(reference_date: datetime = None, generated_by: str = "scheduler") -> int:
    """
    Generates a monthly report for the calendar month containing reference_date
    (defaults to current month). Returns the inserted report id.
    """
    if reference_date is None:
        reference_date = datetime.now(timezone.utc)

    period_start = reference_date.replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    period_end = (period_start + relativedelta(months=1) - timedelta(seconds=1))

    print(f"\n[AuditFlow] Generating MONTHLY report...")
    return insert_audit_report(
        report_type="monthly",
        period_start=period_start,
        period_end=period_end,
        generated_by=generated_by
    )

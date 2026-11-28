# AUD-27: APScheduler cron — generates weekly (Mon 9am) and monthly (1st 9am) reports.
# Runs as a long-lived process alongside the dashboard or in its own container.

from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from reporting.audit_pipeline import generate_weekly_report, generate_monthly_report
from reporting.pdf_generator import generate_pdf
from repository.audit_reports import update_pdf_path

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("AuditFlow-ReportScheduler")


def _run_weekly_report():
    log.info("[ReportScheduler] Generating weekly audit report...")
    try:
        report_id = generate_weekly_report()
        pdf_path  = generate_pdf(report_id)
        update_pdf_path(report_id, pdf_path)
        log.info(f"[ReportScheduler] Weekly report done → id={report_id} pdf={pdf_path}")
    except Exception as exc:
        log.error(f"[ReportScheduler] Weekly report failed: {exc}", exc_info=True)


def _run_monthly_report():
    log.info("[ReportScheduler] Generating monthly audit report...")
    try:
        report_id = generate_monthly_report()
        pdf_path  = generate_pdf(report_id)
        update_pdf_path(report_id, pdf_path)
        log.info(f"[ReportScheduler] Monthly report done → id={report_id} pdf={pdf_path}")
    except Exception as exc:
        log.error(f"[ReportScheduler] Monthly report failed: {exc}", exc_info=True)


def start_report_scheduler():
    scheduler = BlockingScheduler()

    scheduler.add_job(
        func=_run_weekly_report,
        trigger=CronTrigger(day_of_week="mon", hour=9, minute=0),
        id="auditflow_weekly_report",
        name="AuditFlow Weekly Report",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    scheduler.add_job(
        func=_run_monthly_report,
        trigger=CronTrigger(day=1, hour=9, minute=0),
        id="auditflow_monthly_report",
        name="AuditFlow Monthly Report",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    log.info("[ReportScheduler] Started — weekly Mon 09:00 | monthly 1st 09:00")
    log.info("[ReportScheduler] Press Ctrl+C to stop")

    try:
        scheduler.start()
    except KeyboardInterrupt:
        log.info("[ReportScheduler] Stopped.")


if __name__ == "__main__":
    start_report_scheduler()

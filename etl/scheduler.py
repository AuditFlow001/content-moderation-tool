# etl/scheduler.py

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from etl.spark_job import run_etl
import logging

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("AuditFlow-Scheduler")


def start_scheduler():
    """
    Starts the APScheduler that triggers the PySpark ETL job hourly.
    Runs as a blocking process — keep this running in its own terminal
    or Docker container.
    """
    scheduler = BlockingScheduler()

    # Run every hour at minute 0 — e.g. 9:00, 10:00, 11:00
    scheduler.add_job(
        func=run_etl,
        trigger=CronTrigger(minute=0),      # top of every hour
        id="auditflow_etl_hourly",
        name="AuditFlow Hourly ETL",
        replace_existing=True,
        misfire_grace_time=300,             # allow 5 min late start
    )

    log.info("[AuditFlow] Scheduler started — ETL runs every hour at :00")
    log.info("[AuditFlow] Press Ctrl+C to stop")

    try:
        scheduler.start()
    except KeyboardInterrupt:
        log.info("[AuditFlow] Scheduler stopped.")


if __name__ == "__main__":
    start_scheduler()
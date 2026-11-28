# AUD-6/AUD-11: SQS polling loop — drives the moderation agent.
# Polls auditflow-queue, calls the decision engine, writes verdict to DB.

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

import boto3

from moderation.engine import run_agent
from repository.content_events import insert_content_event
from config.logging import get_logger

logger = get_logger("agent")

SQS_QUEUE_URL  = os.environ.get("SQS_QUEUE_URL", "")
AWS_REGION     = os.environ.get("AWS_REGION", "us-east-1")
POLL_WAIT_SECS = int(os.environ.get("SQS_POLL_WAIT", "20"))
MAX_MESSAGES   = int(os.environ.get("SQS_MAX_MESSAGES", "5"))

_sqs = boto3.client("sqs", region_name=AWS_REGION)


def _parse_uploaded_at(ts: str | None) -> datetime:
    if not ts:
        return datetime.now(timezone.utc)
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return datetime.now(timezone.utc)


def _process_message(body: dict) -> None:
    content_id  = body.get("content_id", "unknown")
    s3_key      = body.get("s3_key", "")
    bucket      = body.get("bucket_name")
    file_type   = body.get("file_type", "jpg").lstrip(".")
    file_size   = int(body.get("file_size", 0))
    uploader_id = body.get("uploader_id")
    uploaded_at = _parse_uploaded_at(body.get("uploaded_at"))

    verdict = run_agent(
        content_id=content_id,
        s3_key=s3_key,
        file_type=file_type,
        file_size=file_size,
        uploader_id=uploader_id,
        uploaded_at=uploaded_at,
        bucket=bucket,
    )

    insert_content_event(verdict.to_db_row())
    logger.info(f"[agent] {content_id} → {verdict.verdict} ({verdict.source})")


def poll(once: bool = False) -> None:
    """Poll SQS forever, or with once=True drain the queue and exit (for cron runs)."""
    logger.info(f"Agent started — polling SQS: {SQS_QUEUE_URL} (once={once})")

    if not SQS_QUEUE_URL:
        logger.warning("SQS_QUEUE_URL not set — running in dry-run mode (no messages)")
        if once:
            return
        while True:
            logger.info("Polling... (no queue configured)")
            time.sleep(10)

    while True:
        try:
            response = _sqs.receive_message(
                QueueUrl=SQS_QUEUE_URL,
                MaxNumberOfMessages=MAX_MESSAGES,
                WaitTimeSeconds=POLL_WAIT_SECS,
                AttributeNames=["All"],
            )

            messages = response.get("Messages", [])
            if not messages:
                if once:
                    logger.info("[agent] Queue empty — exiting (once mode)")
                    break
                logger.debug("No messages — waiting...")
                continue

            for msg in messages:
                receipt = msg["ReceiptHandle"]
                body: dict = {}
                try:
                    body = json.loads(msg["Body"])
                    if "Records" in body:
                        for record in body["Records"]:
                            _process_message(record)
                    else:
                        _process_message(body)

                    # Delete only on success — failed messages go to DLQ after 3 retries
                    _sqs.delete_message(QueueUrl=SQS_QUEUE_URL, ReceiptHandle=receipt)

                except Exception as exc:
                    ctx = body.get("content_id"), body.get("bucket_name"), body.get("s3_key")
                    logger.error(
                        f"[agent] Message processing failed "
                        f"(content_id={ctx[0]} bucket={ctx[1]} s3_key={ctx[2]}): {exc}",
                        exc_info=True,
                    )

        except KeyboardInterrupt:
            logger.info("Agent stopped.")
            break
        except Exception as exc:
            logger.error(f"[agent] Poll error: {exc}", exc_info=True)
            time.sleep(5)


if __name__ == "__main__":
    import sys
    poll(once="--once" in sys.argv)

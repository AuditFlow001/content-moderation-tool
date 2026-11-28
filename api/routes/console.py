# Endpoints backing the Next.js console: filtered stats, event log, media upload, PDF reports.

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Literal, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import Response

from config.logging import get_logger
from config.settings import AWS_REGION, RAW_MEDIA_BUCKET
from repository.dashboard_stats import (
    EventFilters,
    fetch_categories_breakdown,
    fetch_daily,
    fetch_distinct_categories,
    fetch_event_by_s3_key,
    fetch_events,
    fetch_fp_rate,
    fetch_sources,
    fetch_summary,
)

router = APIRouter()
logger = get_logger("api.console")

VERDICTS = ("FLAGGED", "REVIEW", "SAFE")
MAX_UPLOAD_BYTES = 200 * 1024 * 1024

# S3 → Lambda notifications are suffix-filtered on lowercase .mp4/.jpg/.png only,
# so normalise the key's extension or the upload never reaches the pipeline.
_EXT_BY_MIME = {"video/mp4": "mp4", "image/jpeg": "jpg", "image/png": "png"}


def _filters(
    start: Optional[date], end: Optional[date], verdict: Optional[str], category: Optional[str]
) -> EventFilters:
    end = end or date.today()
    start = start or end - timedelta(days=30)
    if start > end:
        raise HTTPException(400, "The start date must be on or before the end date.")
    verdicts = tuple(v.strip().upper() for v in (verdict or "").split(",") if v.strip())
    bad = [v for v in verdicts if v not in VERDICTS]
    if bad:
        raise HTTPException(400, "Please choose Safe, Needs review or Flagged.")
    categories = tuple(c.strip() for c in (category or "").split(",") if c.strip())
    return EventFilters(start, end, verdicts, categories)


_FILTER_DOCS = {
    "start": Query(None, description="Inclusive start date (default: 30 days before end)"),
    "end": Query(None, description="Inclusive end date (default: today)"),
    "verdict": Query(None, description="Comma-separated verdicts, e.g. FLAGGED,REVIEW"),
    "category": Query(None, description="Comma-separated categories"),
}


@router.get("/stats")
def stats(
    start: Optional[date] = _FILTER_DOCS["start"],
    end: Optional[date] = _FILTER_DOCS["end"],
    verdict: Optional[str] = _FILTER_DOCS["verdict"],
    category: Optional[str] = _FILTER_DOCS["category"],
):
    f = _filters(start, end, verdict, category)
    return {
        "summary": fetch_summary(f),
        "daily": fetch_daily(f),
        "categories": fetch_categories_breakdown(f),
        "fp_rate": fetch_fp_rate(f),
        "sources": fetch_sources(f),
    }


@router.get("/events")
def events(
    start: Optional[date] = _FILTER_DOCS["start"],
    end: Optional[date] = _FILTER_DOCS["end"],
    verdict: Optional[str] = _FILTER_DOCS["verdict"],
    category: Optional[str] = _FILTER_DOCS["category"],
    limit: int = Query(100, ge=1, le=500),
):
    return fetch_events(_filters(start, end, verdict, category), limit)


@router.get("/categories")
def categories():
    return fetch_distinct_categories()


@router.post("/uploads", status_code=201)
async def upload(file: UploadFile = File(...)):
    ext = _EXT_BY_MIME.get(file.content_type or "")
    if not ext:
        raise HTTPException(415, "Please upload a JPG, PNG or MP4 file.")

    body = await file.read()
    if not body:
        raise HTTPException(400, "That file is empty. Please choose another one.")
    if len(body) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "That file is larger than 200 MB. Please choose a smaller one.")

    stem = (file.filename or "upload").rsplit(".", 1)[0] or "upload"
    key = f"uploads/{uuid.uuid4().hex}_{stem}.{ext}"
    try:
        boto3.client("s3", region_name=AWS_REGION).put_object(
            Bucket=RAW_MEDIA_BUCKET, Key=key, Body=body, ContentType=file.content_type,
        )
    except (ClientError, BotoCoreError):
        logger.exception(f"S3 upload failed for key={key}")
        raise HTTPException(502, "We couldn't upload your file right now. Please try again in a moment.")

    return {"bucket": RAW_MEDIA_BUCKET, "s3_key": key, "size": len(body)}


@router.get("/uploads/result")
def upload_result(s3_key: str = Query(..., min_length=1)):
    """Moderation result for an uploaded object, or {"status": "pending"} until the agent writes it."""
    event = fetch_event_by_s3_key(s3_key)
    return {"status": "done", "event": event} if event else {"status": "pending", "event": None}


@router.post("/reports/{report_type}")
def report(report_type: Literal["weekly", "monthly"]):
    # Imported lazily: pulls in reportlab/matplotlib, only needed for this route.
    from reporting.pdf_generator import generate_manual_pdf

    try:
        report_id, filename, pdf = generate_manual_pdf(report_type)
    except Exception:
        logger.exception(f"Report generation failed (type={report_type})")
        raise HTTPException(500, "We couldn't create the report right now. Please try again in a moment.")
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Report-Id": str(report_id),
        },
    )

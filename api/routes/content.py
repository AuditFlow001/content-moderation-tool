# Content moderation event routes.

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from repository.content_events import (
    list_content_events,
    get_content_event,
    submit_manual_review,
)

router = APIRouter()


class ReviewRequest(BaseModel):
    reviewer_note: Optional[str] = ""


@router.get("")
def list_events(
    verdict:  Optional[str] = Query(None, description="Filter by verdict: SAFE, FLAGGED, REVIEW"),
    category: Optional[str] = Query(None, description="Filter by category"),
    limit:    int            = Query(100, ge=1, le=1000),
):
    return list_content_events(verdict=verdict, category=category, limit=limit)


@router.get("/{content_id}")
def get_event(content_id: str):
    event = get_content_event(content_id)
    if not event:
        raise HTTPException(status_code=404, detail=f"content_id '{content_id}' not found")
    return event


@router.post("/{content_id}/review")
def trigger_review(content_id: str, body: ReviewRequest):
    updated = submit_manual_review(content_id, body.reviewer_note or "")
    if not updated:
        raise HTTPException(
            status_code=404,
            detail=f"content_id '{content_id}' not found or is not FLAGGED"
        )
    return {"message": f"'{content_id}' queued for manual review"}

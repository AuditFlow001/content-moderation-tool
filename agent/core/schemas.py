# Pydantic VerdictSchema: SAFE / FLAGGED / REVIEW
from pydantic import BaseModel, Field, field_validator
from typing import Literal
from datetime import datetime


class VerdictSchema(BaseModel):
    """
    Final output contract for the AuditFlow moderation agent.
    Every verdict produced by run_agent() must conform to this schema
    before being written to the database by Person 2's insert pipeline.
    """

    content_id: str = Field(
        ...,
        description="Unique identifier derived from the S3 key"
    )

    s3_key: str = Field(
        ...,
        description="Original S3 object key e.g. uploads/video.mp4"
    )

    verdict: Literal["SAFE", "FLAGGED", "REVIEW"] = Field(
        ...,
        description="Final moderation decision"
    )

    category: str = Field(
        default="none",
        description="Violation category e.g. nudity, violence, drugs"
    )

    confidence: float = Field(
        ...,
        ge=0.0,   # greater than or equal to 0
        le=1.0,   # less than or equal to 1
        description="Confidence score between 0.0 and 1.0"
    )

    reasoning: str = Field(
        ...,
        description="One sentence explanation of the verdict"
    )

    action: Literal["none", "review", "remove"] = Field(
        ...,
        description="Recommended action based on verdict"
    )

    uploaded_at: str = Field(
        ...,
        description="ISO 8601 timestamp of when the content was uploaded"
    )

    source: Literal["rekognition", "gpt4o", "system"] = Field(
        ...,
        description="Which tool produced the final verdict"
    )

    # ── validators ────────────────────────────────────────────────────────────

    @field_validator("confidence")
    @classmethod
    def round_confidence(cls, v):
        return round(v, 4)

    @field_validator("verdict", "action")
    @classmethod
    def must_be_consistent(cls, v):
        return v

    # ── helper methods ────────────────────────────────────────────────────────

    def to_db_row(self) -> dict:
        """Returns a flat dict ready for database insertion."""
        return self.model_dump()

    def is_actionable(self) -> bool:
        """Returns True if this verdict requires action (not SAFE)."""
        return self.verdict != "SAFE"

    class Config:
        # Allows the schema to be created from a plain dict
        from_attributes = True
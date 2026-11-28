# AUD-12: VerdictSchema — Pydantic validation for all agent output.
# This is the hard contract between the agent layer and the data layer.

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class VerdictSchema(BaseModel):
    content_id: str
    s3_key: str
    verdict: Literal["SAFE", "FLAGGED", "REVIEW"]
    category: str = "none"
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str
    action: Literal["none", "review", "remove"]
    source: Literal["rekognition", "gpt4o", "system"]

    uploader_id: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None
    uploaded_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("verdict", mode="before")
    @classmethod
    def uppercase_verdict(cls, v: str) -> str:
        return v.upper() if isinstance(v, str) else v

    @field_validator("action", "source", mode="before")
    @classmethod
    def lowercase_action_source(cls, v: str) -> str:
        return v.lower() if isinstance(v, str) else v

    def to_db_row(self) -> dict:
        return {
            "content_id":  self.content_id,
            "s3_key":      self.s3_key,
            "verdict":     self.verdict,
            "category":    self.category,
            "confidence":  self.confidence,
            "reasoning":   self.reasoning,
            "action":      self.action,
            "source":      self.source,
            "uploader_id": self.uploader_id,
            "file_type":   self.file_type,
            "file_size":   self.file_size,
            "uploaded_at": self.uploaded_at,
        }

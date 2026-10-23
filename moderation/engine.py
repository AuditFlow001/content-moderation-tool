# AUD-11: Decision engine — central orchestrator.
# Rekognition first (cheap); escalate to GPT-4o Vision only when confidence < 0.75.

from __future__ import annotations

import os
from datetime import datetime, timezone

from domain.verdict import VerdictSchema
from moderation.tools.frame_extractor import extract_frames
from moderation.tools.rekognition import scan_frames
from moderation.tools.vision import analyse_frames

CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.75"))


def _verdict_to_action(verdict: str) -> str:
    return {"SAFE": "none", "FLAGGED": "remove", "REVIEW": "review"}[verdict]


def run_agent(
    content_id: str,
    s3_key: str,
    file_type: str,
    file_size: int = 0,
    uploader_id: str | None = None,
    uploaded_at: datetime | None = None,
    frame_interval: int = 3,
    bucket: str | None = None,
) -> VerdictSchema:
    """
    Full moderation pipeline for a single media item.

    Steps:
      1. Extract frames via OpenCV (or direct base64 for images)
      2. Run Rekognition scan_frames — cheap, fast
      3. If confidence >= 0.75  → trust Rekognition, emit verdict
         If confidence <  0.75  → escalate to GPT-4o Vision
      4. Validate output through VerdictSchema (Pydantic)
      5. Return VerdictSchema — caller is responsible for DB insert
    """
    if uploaded_at is None:
        uploaded_at = datetime.now(timezone.utc)

    print(f"[DecisionEngine] Processing {content_id} ({file_type})")

    frames = extract_frames(s3_key, file_type, frame_interval, bucket=bucket)
    if not frames:
        print(f"[DecisionEngine] No frames extracted for {content_id} — marking REVIEW")
        return VerdictSchema(
            content_id=content_id,
            s3_key=s3_key,
            verdict="REVIEW",
            category="none",
            confidence=0.0,
            reasoning="Frame extraction produced no output — manual review required",
            action="review",
            source="system",
            uploader_id=uploader_id,
            file_type=file_type,
            file_size=file_size,
            uploaded_at=uploaded_at,
        )

    rekog = scan_frames(frames)
    print(f"[DecisionEngine] Rekognition: label={rekog['label']} "
          f"confidence={rekog['confidence']:.3f}")

    if rekog["confidence"] >= CONFIDENCE_THRESHOLD:
        verdict   = "FLAGGED" if rekog["category"] != "none" else "SAFE"
        category  = rekog["category"]
        confidence = rekog["confidence"]
        reasoning = (
            f"Rekognition detected '{rekog['label']}' "
            f"(confidence={rekog['confidence']:.2%})"
        )
        source = "rekognition"

        if rekog["label"] == "none":
            verdict   = "SAFE"
            category  = "none"
            reasoning = "Rekognition found no moderation labels"

    else:
        print(f"[DecisionEngine] Escalating to GPT-4o (rekog confidence "
              f"{rekog['confidence']:.3f} < {CONFIDENCE_THRESHOLD})")
        gpt = analyse_frames(frames)
        verdict    = gpt["verdict"]
        category   = gpt["category"]
        confidence = gpt["confidence"]
        reasoning  = gpt["reasoning"]
        source     = "gpt4o"
        print(f"[DecisionEngine] GPT-4o: verdict={verdict} confidence={confidence:.3f}")

    action = _verdict_to_action(verdict)

    result = VerdictSchema(
        content_id=content_id,
        s3_key=s3_key,
        verdict=verdict,
        category=category,
        confidence=confidence,
        reasoning=reasoning,
        action=action,
        source=source,
        uploader_id=uploader_id,
        file_type=file_type,
        file_size=file_size,
        uploaded_at=uploaded_at,
    )

    print(f"[DecisionEngine] Final verdict: {verdict} | action: {action} | source: {source}")
    return result

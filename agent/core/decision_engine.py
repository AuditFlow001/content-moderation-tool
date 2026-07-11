# run_agent(): frames → Rekog → escalate → verdict
import os
import sys
sys.path.insert(0, '.')

from agent.tools.frame_extractor import extract_frames
from agent.tools.rekognition_tool import rekognition_scan
from agent.tools.vision_tool import vision_deep_check
from agent.core.schemas import VerdictSchema

CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.75"))


def run_agent(payload: dict) -> dict:
    """
    Core orchestrator of AuditFlow.
    Receives the SQS payload from Lambda and runs the full moderation pipeline.

    Flow:
      1. Extract frames from S3
      2. Run Rekognition scan (fast + cheap)
      3. If confidence >= 0.75 → trust Rekognition directly
         If confidence < 0.75  → escalate to GPT-4o Vision
      4. Return standardised verdict dict

    Args:
        payload: {
            content_id, s3_key, bucket,
            file_type, file_size, uploaded_at
        }

    Returns:
        verdict: {
            content_id, s3_key, verdict,
            category, confidence, reasoning,
            action, uploaded_at, source
        }
    """

    content_id  = payload["content_id"]
    s3_key      = payload["s3_key"]
    file_type   = payload["file_type"]
    uploaded_at = payload["uploaded_at"]

    print(f"\n[AuditFlow] ── Starting agent for: {content_id} ──")

    # ── Step 1: Extract frames ───────────────────────────────────────────────
    print("[AuditFlow] Step 1: Extracting frames...")
    frames = extract_frames(
        s3_key=s3_key,
        file_type=file_type,
        frame_interval=int(os.environ.get("FRAME_INTERVAL", "3"))
    )

    if not frames:
        print("[AuditFlow] No frames extracted — marking as REVIEW")
        return _build_verdict(
            content_id=content_id,
            s3_key=s3_key,
            uploaded_at=uploaded_at,
            verdict="REVIEW",
            category="none",
            confidence=0.0,
            reasoning="No frames could be extracted from this file.",
            source="system"
        )

    # ── Step 2: Rekognition scan ─────────────────────────────────────────────
    print("[AuditFlow] Step 2: Running Rekognition scan...")
    rekog_result = rekognition_scan(frames)

    # ── Step 3: Routing decision ─────────────────────────────────────────────
    if rekog_result["confidence"] >= CONFIDENCE_THRESHOLD:
        # Rekognition is confident — trust it directly
        print(f"[AuditFlow] Step 3: Rekognition confident ({rekog_result['confidence']}) — skipping GPT-4o")

        verdict   = "FLAGGED" if rekog_result["flagged"] else "SAFE"
        category  = rekog_result["label"] or "none"
        confidence = rekog_result["confidence"]
        reasoning = f"Rekognition detected: {category}"
        source    = "rekognition"

    else:
        # Rekognition not confident — escalate to GPT-4o Vision
        print(f"[AuditFlow] Step 3: Rekognition low confidence ({rekog_result['confidence']}) — escalating to GPT-4o")

        # Send the most suspicious frame (frame_index) or first frame
        frame_index = rekog_result["frame_index"]
        target_frame = frames[frame_index] if frame_index >= 0 else frames[0]

        gpt_result = vision_deep_check(target_frame)

        verdict    = gpt_result["verdict"]
        category   = gpt_result["category"]
        confidence = gpt_result["confidence"]
        reasoning  = gpt_result["reasoning"]
        source     = "gpt4o"

    # ── Step 4: Build final verdict ──────────────────────────────────────────
    final = _build_verdict(
        content_id=content_id,
        s3_key=s3_key,
        uploaded_at=uploaded_at,
        verdict=verdict,
        category=category,
        confidence=confidence,
        reasoning=reasoning,
        source=source
    )

    print(f"[AuditFlow] ── Final verdict: {final['verdict']} ({final['source']}) ──\n")
    validated=VerdictSchema(**final)
    return validated.to_db_row


# ── helpers ──────────────────────────────────────────────────────────────────

def _build_verdict(
    content_id, s3_key, uploaded_at,
    verdict, category, confidence, reasoning, source
) -> dict:
    """Maps verdict to action and returns the standardised output dict."""

    action_map = {
        "SAFE":    "none",
        "FLAGGED": "remove",
        "REVIEW":  "review",
    }

    return {
        "content_id":  content_id,
        "s3_key":      s3_key,
        "verdict":     verdict,
        "category":    category,
        "confidence":  round(confidence, 4),
        "reasoning":   reasoning,
        "action":      action_map.get(verdict, "review"),
        "uploaded_at": uploaded_at,
        "source":      source,   # rekognition / gpt4o / system
    }
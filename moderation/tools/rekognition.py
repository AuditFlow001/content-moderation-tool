# AUD-9: Rekognition moderation-label detection.
# Returns the top violation label + confidence for routing decisions.

from __future__ import annotations

import base64
import os
import boto3

CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.75"))

_client = boto3.client(
    "rekognition",
    region_name=os.environ.get("AWS_REGION", "us-east-1"),
)

_LABEL_CATEGORY_MAP: dict[str, str] = {
    "Explicit Nudity":       "nudity",
    "Nudity":                "nudity",
    "Suggestive":            "nudity",
    "Violence":              "violence",
    "Visually Disturbing":   "violence",
    "Hate Symbols":          "hate_speech",
    "Drugs & Tobacco":       "drugs",
    "Tobacco":               "drugs",
    "Alcohol":               "drugs",
    "Gambling":              "other",
    "Rude Gestures":         "other",
}


def scan_image(image_bytes: bytes) -> dict:
    """
    Calls Rekognition detect_moderation_labels on raw image bytes.

    Returns:
        {
          "label":      str   — top moderation label name,
          "category":   str   — mapped AuditFlow category,
          "confidence": float — 0.0–1.0,
          "raw":        list  — full label list from Rekognition
        }
    """
    response = _client.detect_moderation_labels(
        Image={"Bytes": image_bytes},
        MinConfidence=0.0,
    )

    labels = response.get("ModerationLabels", [])

    if not labels:
        return {"label": "none", "category": "none", "confidence": 0.0, "raw": []}

    top = max(labels, key=lambda l: l["Confidence"])
    label_name = top["Name"]
    raw_confidence = top["Confidence"] / 100.0

    parent = top.get("ParentName", label_name)
    category = _LABEL_CATEGORY_MAP.get(parent) or _LABEL_CATEGORY_MAP.get(label_name, "other")

    return {
        "label":      label_name,
        "category":   category,
        "confidence": round(raw_confidence, 4),
        "raw":        labels,
    }


def scan_frames(frames_b64: list[str]) -> dict:
    """
    Runs scan_image on each base64 frame and returns the worst result
    (highest confidence violation) across all frames.
    """
    worst: dict = {"label": "none", "category": "none", "confidence": 0.0, "raw": []}

    for b64 in frames_b64:
        image_bytes = base64.b64decode(b64)
        result = scan_image(image_bytes)
        if result["confidence"] > worst["confidence"]:
            worst = result

    return worst

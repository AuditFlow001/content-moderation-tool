# AUD-10: GPT-4o Vision escalation tool.
# Only called when Rekognition confidence < 0.75 (the escalation path).
# Uses detail:low for token-cost control — acceptable because this path
# runs on already low-confidence, ambiguous content.

from __future__ import annotations

import json
import os
from openai import OpenAI

from config.logging import get_logger

logger = get_logger("vision")
_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

_SYSTEM_PROMPT = """You are a content moderation AI. Analyse the image(s) provided and respond ONLY with a JSON object — no explanation, no markdown, no prose.

Required JSON schema:
{
  "verdict":    "SAFE" | "FLAGGED" | "REVIEW",
  "category":   "nudity" | "violence" | "hate_speech" | "drugs" | "other" | "none",
  "confidence": <float 0.0–1.0>,
  "reasoning":  "<one sentence>"
}

Rules:
- verdict=FLAGGED   → content clearly violates policy; category must not be "none"
- verdict=REVIEW    → borderline; human review needed
- verdict=SAFE      → no policy violation; category should be "none"
- confidence        → your certainty in the verdict (not the severity)
- reasoning         → one sentence, factual, no hedging
"""


def analyse_frames(frames_b64: list[str]) -> dict:
    """
    Sends up to 4 base64 frames to GPT-4o Vision and returns a verdict dict.

    Returns:
        {
          "verdict":    str,
          "category":   str,
          "confidence": float,
          "reasoning":  str
        }
    Returns a REVIEW verdict on parse failure so humans can check.
    """
    frames = frames_b64[:4]

    content: list[dict] = [{"type": "text", "text": "Analyse these image(s) for policy violations."}]

    for b64 in frames:
        content.append({
            "type": "image_url",
            "image_url": {
                "url":    f"data:image/jpeg;base64,{b64}",
                "detail": "low",
            },
        })

    try:
        response = _client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user",   "content": content},
            ],
            max_tokens=200,
            temperature=0,
        )

        raw = response.choices[0].message.content.strip()
        result = json.loads(raw)
        if result.get("verdict") not in ("SAFE", "FLAGGED", "REVIEW"):
            raise ValueError(f"Unexpected GPT-4o verdict: {raw!r}")

        return {
            "verdict":    result["verdict"],
            "category":   result.get("category", "none"),
            "confidence": float(result.get("confidence", 0.5)),
            "reasoning":  result.get("reasoning", "GPT-4o analysis"),
        }

    except Exception:
        # Full error goes to logs for developers; reasoning is user-facing (stored + shown in the UI).
        logger.exception("GPT-4o Vision call failed — falling back to REVIEW")
        return {
            "verdict":    "REVIEW",
            "category":   "none",
            "confidence": 0.0,
            "reasoning":  "The detailed AI check couldn't be completed, so this file was sent for human review.",
        }

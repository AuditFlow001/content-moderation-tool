import os
import json
from openai import OpenAI

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))

SYSTEM_PROMPT = """You are a content moderation AI for a video platform.
You will be shown a frame from an uploaded video or an image.
Your job is to detect policy violations.

Respond ONLY with a JSON object in this exact format, no extra text:
{
  "verdict": "SAFE" or "FLAGGED" or "REVIEW",
  "category": "none" or "nudity" or "violence" or "hate_speech" or "drugs" or "other",
  "confidence": a float between 0.0 and 1.0,
  "reasoning": "one sentence explanation"
}

Rules:
- SAFE: no policy violation detected
- FLAGGED: clear violation, high confidence
- REVIEW: ambiguous, needs human review
"""


def vision_deep_check(frame_b64: str) -> dict:
    """
    Sends the most suspicious frame to GPT-4o Vision for deep analysis.
    Returns a structured verdict dict.
    Only called when Rekognition confidence < 0.75.
    """

    response = client.chat.completions.create(
        model="gpt-4o",
        max_tokens=200,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{frame_b64}",
                            "detail": "low"
                        }
                    },
                    {
                        "type": "text",
                        "text": "Analyse this frame for policy violations."
                    }
                ]
            }
        ]
    )

    content = response.choices[0].message.content.strip()

    # Strip markdown fences if GPT wraps in ```json ... ```
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()

    result = json.loads(content)
    print(f"[AuditFlow] GPT-4o verdict: {result}")
    return result
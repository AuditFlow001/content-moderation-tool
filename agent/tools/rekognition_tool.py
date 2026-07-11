import boto3
import base64
import os

CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.75"))

rekognition = boto3.client("rekognition", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def rekognition_scan(frames: list[str]) -> dict:
    """
    Scans a list of base64-encoded frames using AWS Rekognition.
    Calls detect_moderation_labels on each frame.
    Returns the highest-confidence violation found across all frames.

    Output dict:
    {
        "flagged": True/False,
        "label":   "Explicit Nudity" / "Violence" / etc,
        "confidence": 0.91,
        "frame_index": 2
    }
    """
    highest = {
        "flagged": False,
        "label": None,
        "confidence": 0.0,
        "frame_index": -1,
    }

    for i, frame_b64 in enumerate(frames):
        image_bytes = base64.b64decode(frame_b64)

        response = rekognition.detect_moderation_labels(
            Image={"Bytes": image_bytes},
            MinConfidence=50.0,   # cast wide net — we filter by threshold later
        )

        labels = response.get("ModerationLabels", [])

        for label in labels:
            confidence = label["Confidence"] / 100.0   # convert to 0-1 scale

            if confidence > highest["confidence"]:
                highest = {
                    "flagged": confidence >= CONFIDENCE_THRESHOLD,
                    "label":   label["Name"],
                    "confidence": round(confidence, 4),
                    "frame_index": i,
                }

        print(f"[AuditFlow] Frame {i}: {len(labels)} labels found")

    print(f"[AuditFlow] Rekognition result: {highest}")
    return highest
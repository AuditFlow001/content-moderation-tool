# OpenCV keyframe pull every N sec → base64 list
# agent/tools/frame_extractor.py

import cv2
import boto3
import base64
import tempfile
import os

S3_RAW_BUCKET = "auditflow-raw-media"

s3 = boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def extract_frames(s3_key: str, file_type: str, frame_interval: int = 3) -> list[str]:
    """
    Downloads a video/image from auditflow-raw-media and returns
    a list of base64-encoded frames.

    For videos : extracts one keyframe every `frame_interval` seconds.
    For images : converts directly to base64, returns as single-item list.
    """

    if file_type in ("jpg", "jpeg", "png"):
        return _image_to_base64(s3_key)

    return _video_to_frames(s3_key, frame_interval)


# ── private helpers ──────────────────────────────────────────────────────────

def _image_to_base64(s3_key: str) -> list[str]:
    """Downloads image from S3 and returns it as a base64 string in a list."""
    response = s3.get_object(Bucket=S3_RAW_BUCKET, Key=s3_key)
    image_bytes = response["Body"].read()
    encoded = base64.b64encode(image_bytes).decode("utf-8")
    print(f"[AuditFlow] Image encoded: {s3_key}")
    return [encoded]


def _video_to_frames(s3_key: str, frame_interval: int) -> list[str]:
    """
    Downloads video to a temp file, extracts one frame every
    `frame_interval` seconds, returns list of base64-encoded frames.
    """
    frames = []

    # Download video to a temp file
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp_path = tmp.name
        s3.download_fileobj(
            Bucket=S3_RAW_BUCKET,
            Key=s3_key,
            Fileobj=tmp,
        )

    try:
        cap = cv2.VideoCapture(tmp_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 24        # fallback to 24fps
        interval_frames = int(fps * frame_interval)   # e.g. 3s * 24fps = 72

        frame_index = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Only capture every Nth frame
            if frame_index % interval_frames == 0:
                _, buffer = cv2.imencode(".jpg", frame)
                encoded = base64.b64encode(buffer).decode("utf-8")
                frames.append(encoded)

            frame_index += 1

        cap.release()
        print(f"[AuditFlow] Extracted {len(frames)} frames from {s3_key}")

    finally:
        os.remove(tmp_path)   # always clean up temp file

    return frames
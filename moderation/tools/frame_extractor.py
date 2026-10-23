# AUD-8: OpenCV keyframe extraction — downloads from S3, returns base64 frames.

import cv2
import boto3
import base64
import tempfile
import os

S3_RAW_BUCKET = os.environ.get("RAW_MEDIA_BUCKET", "auditflow-raw-media")

s3 = boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def extract_frames(
    s3_key: str,
    file_type: str,
    frame_interval: int = 3,
    bucket: str | None = None,
) -> list[str]:
    """
    Downloads a video/image from S3 and returns a list of base64-encoded frames.

    `bucket` should be the bucket the upload actually landed in (carried on the
    SQS message); falls back to RAW_MEDIA_BUCKET / auditflow-raw-media only
    when the caller doesn't have one.

    For videos : extracts one keyframe every `frame_interval` seconds.
    For images : converts directly to base64, returns as single-item list.
    """
    bucket = bucket or S3_RAW_BUCKET

    if file_type in ("jpg", "jpeg", "png", "image/jpeg", "image/png"):
        return _image_to_base64(bucket, s3_key)

    return _video_to_frames(bucket, s3_key, frame_interval)


def _image_to_base64(bucket: str, s3_key: str) -> list[str]:
    response = s3.get_object(Bucket=bucket, Key=s3_key)
    image_bytes = response["Body"].read()
    encoded = base64.b64encode(image_bytes).decode("utf-8")
    print(f"[AuditFlow] Image encoded: {s3_key}")
    return [encoded]


def _video_to_frames(bucket: str, s3_key: str, frame_interval: int) -> list[str]:
    frames = []

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp_path = tmp.name
        s3.download_fileobj(
            Bucket=bucket,
            Key=s3_key,
            Fileobj=tmp,
        )

    try:
        cap = cv2.VideoCapture(tmp_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 24
        interval_frames = int(fps * frame_interval)

        frame_index = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_index % interval_frames == 0:
                _, buffer = cv2.imencode(".jpg", frame)
                encoded = base64.b64encode(buffer).decode("utf-8")
                frames.append(encoded)

            frame_index += 1

        cap.release()
        print(f"[AuditFlow] Extracted {len(frames)} frames from {s3_key}")

    finally:
        os.remove(tmp_path)

    return frames

# AUD-6: S3-triggered Lambda — extracts metadata from uploaded media and queues it to SQS.
# Deployed manually in AWS console as `auditflow-lambda`; committed here as source of record.

import json
import boto3
import os
import uuid
import urllib.parse
from datetime import datetime, timezone

sqs = boto3.client("sqs", region_name=os.environ["AWS_REGION"])
SQS_QUEUE_URL = os.environ["SQS_QUEUE_URL"]


def get_file_type(key):
    ext = key.rsplit(".", 1)[-1].lower()

    mapping = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "mp4": "video/mp4"
    }

    return mapping.get(
        ext,
        "application/octet-stream"
    )


def lambda_handler(event, context):
    """
    Fires on every S3 PutObject event.
    Extracts file metadata and pushes a structured message to auditflow-queue.
    """

    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        size = record["s3"]["object"].get("size", 0)

        file_type = get_file_type(key)
        content_id = str(uuid.uuid4())
        uploaded_at = datetime.now(timezone.utc).isoformat()

        payload = {
            "content_id": content_id,
            "bucket_name": bucket,
            "s3_key": key,
            "file_type": file_type,
            "file_size": size,
            "uploaded_at": uploaded_at,
            "uploader_id": "test_user",
            "status": "UPLOADED"
        }

        sqs.send_message(
            QueueUrl=SQS_QUEUE_URL,
            MessageBody=json.dumps(payload)
        )

        print(
            f"[AuditFlow] Queued: "
            f"{content_id} ({file_type}, {size} bytes)"
        )

    return {
        "statusCode": 200,
        "body": "Messages queued"
    }

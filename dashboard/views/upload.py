# AUD-22: Upload media to auditflow-raw-media S3 bucket for moderation processing.

import uuid
from datetime import datetime, timezone

import boto3
import streamlit as st
from botocore.exceptions import BotoCoreError, ClientError

_BUCKET = "auditflow-raw-media"
_REGION = "us-east-1"
_ALLOWED_TYPES = ["mp4", "jpg", "jpeg", "png"]
_ALLOWED_MIME = ["video/mp4", "image/jpeg", "image/png"]


def _s3_client():
    return boto3.client("s3", region_name=_REGION)


def _upload(file_bytes: bytes, s3_key: str, content_type: str) -> None:
    client = _s3_client()
    client.put_object(
        Bucket=_BUCKET,
        Key=s3_key,
        Body=file_bytes,
        ContentType=content_type,
    )


def render():
    st.header("Upload Media to S3")
    st.caption(f"Files are uploaded to `s3://{_BUCKET}/` and trigger the moderation pipeline automatically.")

    st.divider()

    uploaded_file = st.file_uploader(
        "Choose a video or image",
        type=_ALLOWED_TYPES,
        help="Supported formats: MP4, JPG, PNG",
    )

    if uploaded_file is None:
        st.info("Upload a file to begin. The Lambda trigger will pick it up and queue it for moderation.")
        return

    # ── File details preview ──────────────────────────────────────────────────
    col1, col2, col3 = st.columns(3)
    col1.metric("File name", uploaded_file.name)
    col2.metric("Size", f"{uploaded_file.size / 1024:.1f} KB")
    col3.metric("Type", uploaded_file.type)

    if uploaded_file.type.startswith("image/"):
        st.image(uploaded_file, caption="Preview", width=400)
    elif uploaded_file.type == "video/mp4":
        st.video(uploaded_file)

    st.divider()

    # ── S3 key customisation ──────────────────────────────────────────────────
    with st.expander("Advanced — S3 key options", expanded=False):
        prefix = st.text_input(
            "S3 folder prefix (optional)",
            value="uploads/",
            help="e.g. 'uploads/' or 'team/video/'. Leave blank to upload to the bucket root.",
        )
        custom_name = st.text_input(
            "Override filename (optional)",
            value="",
            placeholder=uploaded_file.name,
            help="Leave blank to use the original filename with a UUID prefix.",
        )

    ext = uploaded_file.name.rsplit(".", 1)[-1].lower()
    base_name = custom_name.strip() if custom_name.strip() else f"{uuid.uuid4().hex}_{uploaded_file.name}"
    s3_key = f"{prefix.strip('/')}/{base_name}".lstrip("/")

    st.code(f"s3://{_BUCKET}/{s3_key}", language=None)

    # ── Upload button ─────────────────────────────────────────────────────────
    if st.button("Upload to S3", type="primary", use_container_width=True):
        file_bytes = uploaded_file.getvalue()
        with st.spinner(f"Uploading {uploaded_file.name} …"):
            try:
                _upload(file_bytes, s3_key, uploaded_file.type)
                st.success(f"Uploaded successfully → `s3://{_BUCKET}/{s3_key}`")
                st.info(
                    "The S3 event trigger will invoke Lambda within seconds, "
                    "enqueue the item to SQS, and the agent will process it shortly. "
                    "Check the **Content Log** page for the moderation result."
                )
            except ClientError as e:
                code = e.response["Error"]["Code"]
                msg = e.response["Error"]["Message"]
                st.error(f"S3 error [{code}]: {msg}")
            except BotoCoreError as e:
                st.error(f"AWS connection error: {e}")
            except Exception as e:
                st.error(f"Unexpected error: {e}")

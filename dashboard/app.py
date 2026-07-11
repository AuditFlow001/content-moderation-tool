import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

import boto3
import streamlit as st
from agent.tools.frame_extractor import extract_frames
from shared.config import AWS_REGION, RAW_MEDIA_BUCKET

st.set_page_config(page_title="AuditFlow", layout="wide")
st.title("AuditFlow Dashboard")

# ── Frame Extractor Tester ────────────────────────────────────────────────────

st.header("Frame Extractor Tester")

_endpoint = os.getenv("LOCALSTACK_ENDPOINT")  # set this for local dev
_s3 = boto3.client(
    "s3",
    region_name=AWS_REGION,
    endpoint_url=_endpoint or None,
)

uploaded = st.file_uploader(
    "Upload a media file to test frame extraction",
    type=["jpg", "jpeg", "png", "mp4"],
)

frame_interval = st.slider("Frame interval (seconds, videos only)", 1, 10, 3)

if uploaded and st.button("Upload to S3 & Extract Frames"):
    s3_key = f"test/{uploaded.name}"
    file_ext = uploaded.name.rsplit(".", 1)[-1].lower()

    with st.spinner(f"Uploading {uploaded.name} to s3://{RAW_MEDIA_BUCKET}/{s3_key} …"):
        _s3.upload_fileobj(uploaded, RAW_MEDIA_BUCKET, s3_key)
    st.success(f"Uploaded → `{s3_key}`")

    with st.spinner("Extracting frames …"):
        frames = extract_frames(s3_key, file_ext, frame_interval)

    st.info(f"Extracted **{len(frames)}** frame(s)")

    cols = st.columns(min(len(frames), 4))
    for i, b64 in enumerate(frames):
        cols[i % 4].image(
            f"data:image/jpeg;base64,{b64}",
            caption=f"Frame {i + 1}",
            use_container_width=True,
        )

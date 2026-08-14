# AUD-22/23: AuditFlow Streamlit dashboard — multi-page moderation monitoring.

import streamlit as st

# NOTE: this package is deliberately named `views`, not `pages` — Streamlit
# treats a `pages/` dir next to the entrypoint as auto-discovered multipage
# scripts and runs each standalone, which collides with our manual nav below.
from dashboard.views import overview, content_log, user_risk, upload

st.set_page_config(
    page_title="AuditFlow",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar navigation ────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🛡️ AuditFlow")
    st.caption("Content Moderation Pipeline")
    st.divider()

    page = st.radio(
        "Navigate",
        options=["Overview", "Content Log", "User Risk", "Upload Media"],
        label_visibility="collapsed",
    )

    st.divider()
    st.caption("AuditFlow · auditflowlens")

# ── Page routing ──────────────────────────────────────────────────────────────
if page == "Overview":
    overview.render()
elif page == "Content Log":
    content_log.render()
elif page == "User Risk":
    user_risk.render()
elif page == "Upload Media":
    upload.render()

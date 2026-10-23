# AUD-26: Sidebar "Reports" panel — generate a compliance PDF on demand and download it.

import streamlit as st

from reporting.pdf_generator import generate_manual_pdf

_STATE_KEY = "generated_report"


def render_report_panel():
    st.subheader("Reports")
    report_type = st.radio(
        "Report period",
        options=["weekly", "monthly"],
        format_func=lambda t: "Last 7 days" if t == "weekly" else "This month",
        horizontal=True,
        key="report_type",
    )

    if st.button("📄 Generate report", use_container_width=True):
        try:
            with st.spinner("Generating PDF..."):
                report_id, filename, pdf = generate_manual_pdf(report_type)
            st.session_state[_STATE_KEY] = {"id": report_id, "filename": filename, "pdf": pdf}
        except Exception as e:
            st.session_state.pop(_STATE_KEY, None)
            st.error(f"Report generation failed: {e}")

    report = st.session_state.get(_STATE_KEY)
    if report:
        st.download_button(
            "⬇️ Download report",
            data=report["pdf"],
            file_name=report["filename"],
            mime="application/pdf",
            use_container_width=True,
        )
        st.caption(f"Report #{report['id']} ready")

# AUD-22/23: User Risk page — repeat offender leaderboard + risk band filter.

import streamlit as st
import pandas as pd
from repository.db import get_connection

BAND_COLORS = {"HIGH": "🔴", "MEDIUM": "🟡", "LOW": "🟢"}


def _fetch_risk_scores(band_filter: list[str]) -> pd.DataFrame:
    conditions = []
    params: list = []

    if band_filter:
        placeholders = ", ".join(["%s"] * len(band_filter))
        conditions.append(f"risk_band IN ({placeholders})")
        params.extend(band_filter)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    sql = f"""
        SELECT
            uploader_id,
            risk_band,
            total_flags,
            flags_last_7d,
            most_common_category,
            last_flag_at,
            run_date
        FROM user_risk_scores
        {where}
        ORDER BY total_flags DESC, flags_last_7d DESC;
    """

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        cols = ["uploader_id", "risk_band", "total_flags", "flags_last_7d",
                "most_common_category", "last_flag_at", "run_date"]
        return pd.DataFrame(rows, columns=cols)
    finally:
        conn.close()


def _fetch_band_counts() -> dict:
    sql = """
        SELECT risk_band, COUNT(*) AS count
        FROM user_risk_scores
        GROUP BY risk_band;
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            return {row[0]: row[1] for row in cur.fetchall()}
    finally:
        conn.close()


def render():
    st.header("User Risk Scores")

    # ── KPIs ──────────────────────────────────────────────────────────────────
    try:
        band_counts = _fetch_band_counts()
    except Exception as e:
        st.error(f"Database error: {e}")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("🔴 HIGH Risk Users",   band_counts.get("HIGH",   0))
    c2.metric("🟡 MEDIUM Risk Users", band_counts.get("MEDIUM", 0))
    c3.metric("🟢 LOW Risk Users",    band_counts.get("LOW",    0))

    st.divider()

    # ── Filter ────────────────────────────────────────────────────────────────
    band_filter = st.multiselect(
        "Risk Band",
        options=["HIGH", "MEDIUM", "LOW"],
        default=["HIGH", "MEDIUM"],
    )

    # ── Leaderboard ───────────────────────────────────────────────────────────
    try:
        df = _fetch_risk_scores(band_filter)
    except Exception as e:
        st.error(f"Database error: {e}")
        return

    if df.empty:
        st.info("No users match the selected risk bands.")
        return

    df["risk_band"] = df["risk_band"].map(lambda b: f"{BAND_COLORS.get(b, '')} {b}")

    st.dataframe(
        df.rename(columns={
            "uploader_id":           "User",
            "risk_band":             "Risk Band",
            "total_flags":           "Total Flags",
            "flags_last_7d":         "Flags (7d)",
            "most_common_category":  "Top Category",
            "last_flag_at":          "Last Flagged",
            "run_date":              "Scored On",
        }),
        use_container_width=True,
        hide_index=True,
    )

    st.caption(f"{len(df)} users shown")

    # ── Per-user drilldown ────────────────────────────────────────────────────
    st.subheader("User Content History")
    selected_user = st.selectbox("Select user", df["User"].tolist() if "User" in df.columns else [])

    if selected_user:
        sql = """
            SELECT content_id, verdict, category, confidence, uploaded_at
            FROM content_events
            WHERE uploader_id = %s
            ORDER BY uploaded_at DESC
            LIMIT 50;
        """
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (selected_user,))
                history = cur.fetchall()
        finally:
            conn.close()

        if history:
            hist_df = pd.DataFrame(
                history,
                columns=["Content ID", "Verdict", "Category", "Confidence", "Uploaded At"]
            )
            hist_df["Confidence"] = hist_df["Confidence"].apply(lambda c: f"{float(c):.1%}")
            st.dataframe(hist_df, use_container_width=True, hide_index=True)
        else:
            st.info("No content history found for this user.")

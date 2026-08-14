# AUD-22/23: Content log page — filterable content_events table with verdict badges.

import streamlit as st
import pandas as pd
from repository.db import get_connection

VERDICT_COLORS = {
    "FLAGGED": "🔴",
    "REVIEW":  "🟡",
    "SAFE":    "🟢",
}


def _fetch_events(
    verdict_filter: list[str],
    category_filter: str,
    limit: int,
) -> pd.DataFrame:
    conditions = []
    params: list = []

    if verdict_filter:
        placeholders = ", ".join(["%s"] * len(verdict_filter))
        conditions.append(f"verdict IN ({placeholders})")
        params.extend(verdict_filter)

    if category_filter and category_filter != "All":
        conditions.append("category = %s")
        params.append(category_filter)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    sql = f"""
        SELECT
            content_id,
            verdict,
            category,
            confidence,
            source,
            uploader_id,
            file_type,
            uploaded_at,
            reasoning
        FROM content_events
        {where}
        ORDER BY uploaded_at DESC
        LIMIT %s;
    """
    params.append(limit)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        cols = ["content_id", "verdict", "category", "confidence",
                "source", "uploader_id", "file_type", "uploaded_at", "reasoning"]
        return pd.DataFrame(rows, columns=cols)
    finally:
        conn.close()


def _fetch_categories() -> list[str]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT category FROM content_events ORDER BY category;")
            return [r[0] for r in cur.fetchall()]
    finally:
        conn.close()


def render():
    st.header("Content Event Log")

    # ── Filters ───────────────────────────────────────────────────────────────
    col1, col2, col3 = st.columns([2, 2, 1])

    with col1:
        verdict_filter = st.multiselect(
            "Verdict",
            options=["FLAGGED", "REVIEW", "SAFE"],
            default=["FLAGGED", "REVIEW"],
        )

    try:
        categories = ["All"] + _fetch_categories()
    except Exception:
        categories = ["All"]

    with col2:
        category_filter = st.selectbox("Category", options=categories)

    with col3:
        limit = st.selectbox("Rows", options=[50, 100, 250, 500], index=1)

    # ── Table ─────────────────────────────────────────────────────────────────
    try:
        df = _fetch_events(verdict_filter, category_filter, limit)
    except Exception as e:
        st.error(f"Database error: {e}")
        return

    if df.empty:
        st.info("No records match the selected filters.")
        return

    # Add emoji badges to verdict column
    df["verdict"] = df["verdict"].map(lambda v: f"{VERDICT_COLORS.get(v, '')} {v}")
    df["confidence"] = df["confidence"].apply(lambda c: f"{float(c):.1%}")

    st.dataframe(
        df.rename(columns={
            "content_id":  "Content ID",
            "verdict":     "Verdict",
            "category":    "Category",
            "confidence":  "Confidence",
            "source":      "Source",
            "uploader_id": "Uploader",
            "file_type":   "Type",
            "uploaded_at": "Uploaded At",
            "reasoning":   "Reasoning",
        }),
        use_container_width=True,
        hide_index=True,
    )

    st.caption(f"Showing {len(df)} records")

    # ── Detail expander ───────────────────────────────────────────────────────
    st.subheader("Inspect Record")
    content_ids = df["Content ID"].tolist() if "Content ID" in df.columns else []
    if content_ids:
        selected = st.selectbox("Select content ID", content_ids)
        row = df[df["Content ID"] == selected]
        if not row.empty:
            st.json(row.iloc[0].to_dict())

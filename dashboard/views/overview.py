# AUD-22/23: Overview page — flag volume, category breakdown, false-positive rate, trends.

import streamlit as st
import pandas as pd
from repository.db import get_connection


def _fetch_flag_rate_by_category() -> pd.DataFrame:
    sql = """
        SELECT
            category,
            COUNT(*) AS total_count,
            COUNT(*) FILTER (WHERE verdict = 'FLAGGED') AS flagged_count,
            ROUND(
                COUNT(*) FILTER (WHERE verdict = 'FLAGGED')::NUMERIC
                / NULLIF(COUNT(*), 0) * 100, 2
            ) AS flag_rate_pct
        FROM content_events
        GROUP BY category
        ORDER BY flagged_count DESC;
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
        return pd.DataFrame(rows, columns=["category", "total_count", "flagged_count", "flag_rate_pct"])
    finally:
        conn.close()


def _fetch_daily_trends(days: int = 30) -> pd.DataFrame:
    sql = """
        SELECT
            DATE_TRUNC('day', uploaded_at)::DATE AS day,
            verdict,
            COUNT(*) AS count
        FROM content_events
        WHERE uploaded_at >= NOW() - INTERVAL '%s days'
        GROUP BY 1, 2
        ORDER BY 1, 2;
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (days,))
            rows = cur.fetchall()
        return pd.DataFrame(rows, columns=["day", "verdict", "count"])
    finally:
        conn.close()


def _fetch_total_stats() -> dict:
    sql = """
        SELECT
            COUNT(*)                                         AS total,
            COUNT(*) FILTER (WHERE verdict = 'FLAGGED')     AS flagged,
            COUNT(*) FILTER (WHERE verdict = 'REVIEW')      AS review,
            COUNT(*) FILTER (WHERE verdict = 'SAFE')        AS safe
        FROM content_events;
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            row = cur.fetchone()
        total, flagged, review, safe = row
        total = total or 0
        return {
            "total":       total,
            "flagged":     flagged or 0,
            "review":      review or 0,
            "safe":        safe or 0,
            "flag_rate":   round(flagged / total * 100, 1) if total else 0.0,
        }
    finally:
        conn.close()


def render():
    st.header("Overview")

    try:
        stats = _fetch_total_stats()
    except Exception as e:
        st.error(f"Database connection failed: {e}")
        st.info("Make sure PostgreSQL is running and the schema has been applied.")
        return

    # ── KPI metrics ───────────────────────────────────────────────────────────
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Content",    f"{stats['total']:,}")
    c2.metric("Flagged",          f"{stats['flagged']:,}")
    c3.metric("Under Review",     f"{stats['review']:,}")
    c4.metric("Safe",             f"{stats['safe']:,}")
    c5.metric("Flag Rate",        f"{stats['flag_rate']}%")

    st.divider()

    # ── Daily trend chart ─────────────────────────────────────────────────────
    st.subheader("Daily Flag Volume (last 30 days)")
    days_back = st.slider("Days to show", 7, 90, 30, key="overview_days")
    trend_df = _fetch_daily_trends(days_back)

    if trend_df.empty:
        st.info("No data yet. Run the seed script or process some content.")
    else:
        pivot = trend_df.pivot_table(
            index="day", columns="verdict", values="count", aggfunc="sum", fill_value=0
        ).reset_index()
        pivot.columns.name = None
        st.line_chart(pivot.set_index("day"))

    # ── Category breakdown ────────────────────────────────────────────────────
    st.subheader("Flag Rate by Category")
    cat_df = _fetch_flag_rate_by_category()

    if cat_df.empty:
        st.info("No category data available.")
    else:
        col_left, col_right = st.columns(2)

        with col_left:
            st.bar_chart(
                cat_df.set_index("category")["flagged_count"],
                use_container_width=True,
            )

        with col_right:
            st.dataframe(
                cat_df.rename(columns={
                    "category":      "Category",
                    "total_count":   "Total",
                    "flagged_count": "Flagged",
                    "flag_rate_pct": "Flag Rate %",
                }),
                use_container_width=True,
                hide_index=True,
            )

    # ── Source breakdown ──────────────────────────────────────────────────────
    st.subheader("Verdict Source Distribution")
    src_sql = """
        SELECT source, COUNT(*) AS count FROM content_events GROUP BY source ORDER BY count DESC;
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(src_sql)
            src_rows = cur.fetchall()
    finally:
        conn.close()

    if src_rows:
        src_df = pd.DataFrame(src_rows, columns=["source", "count"])
        st.bar_chart(src_df.set_index("source")["count"])

# AUD-22/23/24/25: Overview page — filtered live stats, flag volume, category breakdown, false-positive rate.

import altair as alt
import streamlit as st
import pandas as pd
from dashboard.filters import CACHE_TTL_SECONDS, Filters
from repository.db import get_connection


def _query(sql: str, params: list) -> list[tuple]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def _fetch_flag_rate_by_category(f: Filters) -> pd.DataFrame:
    where, params = f.where()
    sql = f"""
        SELECT
            category,
            COUNT(*) AS total_count,
            COUNT(*) FILTER (WHERE verdict = 'FLAGGED') AS flagged_count,
            ROUND(
                COUNT(*) FILTER (WHERE verdict = 'FLAGGED')::NUMERIC
                / NULLIF(COUNT(*), 0) * 100, 2
            ) AS flag_rate_pct
        FROM content_events
        {where}
        GROUP BY category
        ORDER BY flagged_count DESC;
    """
    rows = _query(sql, params)
    return pd.DataFrame(rows, columns=["category", "total_count", "flagged_count", "flag_rate_pct"])


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def _fetch_daily_trends(f: Filters) -> pd.DataFrame:
    where, params = f.where()
    sql = f"""
        SELECT
            DATE_TRUNC('day', uploaded_at)::DATE AS day,
            verdict,
            COUNT(*) AS count
        FROM content_events
        {where}
        GROUP BY 1, 2
        ORDER BY 1, 2;
    """
    return pd.DataFrame(_query(sql, params), columns=["day", "verdict", "count"])


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def _fetch_total_stats(f: Filters) -> dict:
    where, params = f.where()
    sql = f"""
        SELECT
            COUNT(*)                                         AS total,
            COUNT(*) FILTER (WHERE verdict = 'FLAGGED')     AS flagged,
            COUNT(*) FILTER (WHERE verdict = 'REVIEW')      AS review,
            COUNT(*) FILTER (WHERE verdict = 'SAFE')        AS safe
        FROM content_events
        {where};
    """
    total, flagged, review, safe = _query(sql, params)[0]
    return {
        "total":     total or 0,
        "flagged":   flagged or 0,
        "review":    review or 0,
        "safe":      safe or 0,
        "flag_rate": round(flagged / total * 100, 1) if total else 0.0,
    }


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def _fetch_source_distribution(f: Filters) -> pd.DataFrame:
    where, params = f.where()
    sql = f"""
        SELECT source, COUNT(*) AS count FROM content_events
        {where}
        GROUP BY source ORDER BY count DESC;
    """
    return pd.DataFrame(_query(sql, params), columns=["source", "count"])


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def _fetch_fp_rate_trend(f: Filters) -> pd.DataFrame:
    """Daily false-positive rate: REVIEW events a human later cleared / all resolved REVIEW events."""
    where, params = f.where()
    sql = f"""
        SELECT
            DATE_TRUNC('day', uploaded_at)::DATE AS day,
            COUNT(*) FILTER (WHERE review_outcome = 'cleared') AS cleared,
            COUNT(*) AS resolved,
            ROUND(
                COUNT(*) FILTER (WHERE review_outcome = 'cleared')::NUMERIC
                / NULLIF(COUNT(*), 0) * 100, 2
            ) AS fp_rate_pct
        FROM content_events
        {where} AND verdict = 'REVIEW' AND review_outcome IS NOT NULL
        GROUP BY 1
        ORDER BY 1;
    """
    return pd.DataFrame(_query(sql, params), columns=["day", "cleared", "resolved", "fp_rate_pct"])


VERDICT_COLORS = {"FLAGGED": "#d62728", "REVIEW": "#ff9f1c", "SAFE": "#2ca02c"}


def _flag_volume_chart(trend_df: pd.DataFrame) -> alt.Chart:
    return (
        alt.Chart(trend_df)
        .mark_line(point=True)
        .encode(
            x=alt.X("day:T", title="Day"),
            y=alt.Y("count:Q", title="Items"),
            color=alt.Color(
                "verdict:N",
                title="Verdict",
                scale=alt.Scale(domain=list(VERDICT_COLORS), range=list(VERDICT_COLORS.values())),
            ),
            tooltip=[
                alt.Tooltip("day:T", title="Day"),
                alt.Tooltip("verdict:N", title="Verdict"),
                alt.Tooltip("count:Q", title="Items"),
            ],
        )
        .properties(height=320)
        .interactive(bind_y=False)
    )


def _category_chart(cat_df: pd.DataFrame) -> alt.Chart:
    return (
        alt.Chart(cat_df)
        .mark_bar(color=VERDICT_COLORS["FLAGGED"])
        .encode(
            x=alt.X("flagged_count:Q", title="Flagged"),
            y=alt.Y("category:N", sort="-x", title=None),
            tooltip=[
                alt.Tooltip("category:N", title="Category"),
                alt.Tooltip("flagged_count:Q", title="Flagged"),
                alt.Tooltip("total_count:Q", title="Total"),
                alt.Tooltip("flag_rate_pct:Q", title="Flag rate %"),
            ],
        )
        .properties(height=max(120, 36 * len(cat_df)))
    )


def _fp_rate_chart(fp_df: pd.DataFrame) -> alt.Chart:
    return (
        alt.Chart(fp_df)
        .mark_line(point=True, color=VERDICT_COLORS["REVIEW"])
        .encode(
            x=alt.X("day:T", title="Day"),
            y=alt.Y("fp_rate_pct:Q", title="False positive rate (%)", scale=alt.Scale(domain=[0, 100])),
            tooltip=[
                alt.Tooltip("day:T", title="Day"),
                alt.Tooltip("fp_rate_pct:Q", title="FP rate %"),
                alt.Tooltip("cleared:Q", title="Cleared"),
                alt.Tooltip("resolved:Q", title="Resolved reviews"),
            ],
        )
        .properties(height=320)
        .interactive(bind_y=False)
    )


def render(filters: Filters):
    st.header("Overview")
    st.caption(f"{filters.start:%b %d, %Y} → {filters.end:%b %d, %Y}")

    try:
        stats = _fetch_total_stats(filters)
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
    st.subheader("Daily Flag Volume")
    trend_df = _fetch_daily_trends(filters)

    if trend_df.empty:
        st.info("No data for the selected filters.")
    else:
        st.altair_chart(_flag_volume_chart(trend_df), use_container_width=True)

    # ── Category breakdown ────────────────────────────────────────────────────
    st.subheader("Flag Rate by Category")
    cat_df = _fetch_flag_rate_by_category(filters)

    if cat_df.empty:
        st.info("No category data available.")
    else:
        col_left, col_right = st.columns(2)

        with col_left:
            st.altair_chart(_category_chart(cat_df), use_container_width=True)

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

    # ── False-positive rate ───────────────────────────────────────────────────
    st.subheader("False Positive Rate")
    st.caption("Share of REVIEW items that a human reviewer later cleared, by upload day.")
    fp_df = _fetch_fp_rate_trend(filters)

    if fp_df.empty:
        st.info("No resolved reviews for the selected filters (the Verdict filter must include REVIEW).")
    else:
        resolved, cleared = int(fp_df["resolved"].sum()), int(fp_df["cleared"].sum())
        st.metric("Overall false positive rate", f"{cleared / resolved * 100:.1f}%",
                  help=f"{cleared:,} cleared of {resolved:,} resolved reviews")
        st.altair_chart(_fp_rate_chart(fp_df), use_container_width=True)

    # ── Source breakdown ──────────────────────────────────────────────────────
    st.subheader("Verdict Source Distribution")
    src_df = _fetch_source_distribution(filters)
    if not src_df.empty:
        st.bar_chart(src_df.set_index("source")["count"])

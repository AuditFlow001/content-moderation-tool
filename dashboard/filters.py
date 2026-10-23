# AUD-24: Shared sidebar filters (date range, verdict, category) for dashboard pages.

from dataclasses import dataclass
from datetime import date, timedelta

import streamlit as st
from repository.db import get_connection

VERDICTS = ("FLAGGED", "REVIEW", "SAFE")
CACHE_TTL_SECONDS = 30


@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    verdicts: tuple[str, ...]
    categories: tuple[str, ...]

    def where(self) -> tuple[str, list]:
        """Build a parameterised WHERE clause for content_events."""
        conditions = ["uploaded_at >= %s", "uploaded_at < %s"]
        # end date is inclusive in the UI, so query up to the next midnight
        params: list = [self.start, self.end + timedelta(days=1)]

        if self.verdicts:
            conditions.append("verdict = ANY(%s)")
            params.append(list(self.verdicts))
        if self.categories:
            conditions.append("category = ANY(%s)")
            params.append(list(self.categories))

        return "WHERE " + " AND ".join(conditions), params


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def _fetch_categories() -> list[str]:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT category FROM content_events ORDER BY category;")
            return [r[0] for r in cur.fetchall()]
    finally:
        conn.close()


def render_sidebar_filters() -> Filters:
    """Render the filter widgets in the sidebar and return their current values."""
    st.subheader("Filters")

    today = date.today()
    picked = st.date_input(
        "Date range",
        value=(today - timedelta(days=30), today),
        max_value=today,
        key="flt_dates",
    )
    # date_input returns a 1-tuple while the user has picked only the start date
    if isinstance(picked, (list, tuple)) and len(picked) == 2:
        start, end = picked
    else:
        start = end = picked[0] if isinstance(picked, (list, tuple)) else picked

    verdicts = st.multiselect(
        "Verdict", options=list(VERDICTS), default=list(VERDICTS), key="flt_verdicts"
    )

    try:
        category_options = _fetch_categories()
    except Exception:
        category_options = []
    categories = st.multiselect(
        "Category",
        options=category_options,
        placeholder="All categories",
        key="flt_categories",
    )

    if st.button("🔄 Refresh data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    st.caption(f"Live data · cached up to {CACHE_TTL_SECONDS}s")

    return Filters(start, end, tuple(verdicts), tuple(categories))

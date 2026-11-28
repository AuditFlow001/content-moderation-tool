# Read-only aggregate queries over content_events for the web console.
# Ported from the former Streamlit overview/content-log views.

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import psycopg2.extras

from repository.db import get_connection


@dataclass(frozen=True)
class EventFilters:
    start: date
    end: date                       # inclusive
    verdicts: tuple[str, ...] = field(default_factory=tuple)
    categories: tuple[str, ...] = field(default_factory=tuple)

    def where(self) -> tuple[str, list]:
        conditions = ["uploaded_at >= %s", "uploaded_at < %s"]
        params: list = [self.start, self.end + timedelta(days=1)]
        if self.verdicts:
            conditions.append("verdict = ANY(%s)")
            params.append(list(self.verdicts))
        if self.categories:
            conditions.append("category = ANY(%s)")
            params.append(list(self.categories))
        return "WHERE " + " AND ".join(conditions), params


def _rows(sql: str, params: list) -> list[dict]:
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def fetch_summary(f: EventFilters) -> dict:
    where, params = f.where()
    row = _rows(f"""
        SELECT
            COUNT(*)                                     AS total,
            COUNT(*) FILTER (WHERE verdict = 'FLAGGED')  AS flagged,
            COUNT(*) FILTER (WHERE verdict = 'REVIEW')   AS review,
            COUNT(*) FILTER (WHERE verdict = 'SAFE')     AS safe
        FROM content_events {where};
    """, params)[0]
    total = row["total"] or 0
    row["flag_rate"] = round(row["flagged"] / total * 100, 1) if total else 0.0
    return row


def fetch_daily(f: EventFilters) -> list[dict]:
    where, params = f.where()
    return _rows(f"""
        SELECT DATE_TRUNC('day', uploaded_at)::DATE AS day, verdict, COUNT(*) AS count
        FROM content_events {where}
        GROUP BY 1, 2 ORDER BY 1, 2;
    """, params)


def fetch_categories_breakdown(f: EventFilters) -> list[dict]:
    where, params = f.where()
    return _rows(f"""
        SELECT
            category,
            COUNT(*) AS total_count,
            COUNT(*) FILTER (WHERE verdict = 'FLAGGED') AS flagged_count,
            ROUND(COUNT(*) FILTER (WHERE verdict = 'FLAGGED')::NUMERIC
                  / NULLIF(COUNT(*), 0) * 100, 2)::FLOAT AS flag_rate_pct
        FROM content_events {where}
        GROUP BY category ORDER BY flagged_count DESC;
    """, params)


def fetch_fp_rate(f: EventFilters) -> list[dict]:
    """REVIEW items a human later cleared / all resolved REVIEW items, by upload day."""
    where, params = f.where()
    return _rows(f"""
        SELECT
            DATE_TRUNC('day', uploaded_at)::DATE AS day,
            COUNT(*) FILTER (WHERE review_outcome = 'cleared') AS cleared,
            COUNT(*) AS resolved,
            ROUND(COUNT(*) FILTER (WHERE review_outcome = 'cleared')::NUMERIC
                  / NULLIF(COUNT(*), 0) * 100, 2)::FLOAT AS fp_rate_pct
        FROM content_events
        {where} AND verdict = 'REVIEW' AND review_outcome IS NOT NULL
        GROUP BY 1 ORDER BY 1;
    """, params)


def fetch_sources(f: EventFilters) -> list[dict]:
    where, params = f.where()
    return _rows(f"""
        SELECT source, COUNT(*) AS count FROM content_events {where}
        GROUP BY source ORDER BY count DESC;
    """, params)


def fetch_events(f: EventFilters, limit: int) -> list[dict]:
    where, params = f.where()
    return _rows(f"""
        SELECT content_id, s3_key, verdict, category, confidence::FLOAT AS confidence,
               source, action, uploader_id, file_type, file_size, uploaded_at,
               reasoning, review_outcome
        FROM content_events {where}
        ORDER BY uploaded_at DESC
        LIMIT %s;
    """, params + [limit])


def fetch_event_by_s3_key(s3_key: str) -> dict | None:
    rows = _rows("""
        SELECT content_id, s3_key, verdict, category, confidence::FLOAT AS confidence,
               source, action, uploader_id, file_type, file_size, uploaded_at,
               reasoning, review_outcome
        FROM content_events WHERE s3_key = %s
        ORDER BY uploaded_at DESC LIMIT 1;
    """, [s3_key])
    return rows[0] if rows else None


def fetch_distinct_categories() -> list[str]:
    return [r["category"] for r in _rows(
        "SELECT DISTINCT category FROM content_events ORDER BY category;", []
    )]

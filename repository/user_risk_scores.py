from __future__ import annotations

import psycopg2.extras
from datetime import datetime, timezone

from repository.db import get_connection


def upsert_user_risk_score(risk_row: dict) -> None:
    """
    Upserts a single user risk score. One row per uploader_id — always refreshes.
    """
    sql = """
        INSERT INTO user_risk_scores (
            uploader_id, total_flags, flags_last_7d,
            last_flag_at, most_common_category, risk_band,
            run_date, updated_at
        )
        VALUES (
            %(uploader_id)s, %(total_flags)s, %(flags_last_7d)s,
            %(last_flag_at)s, %(most_common_category)s, %(risk_band)s,
            %(run_date)s, NOW()
        )
        ON CONFLICT (uploader_id) DO UPDATE SET
            total_flags           = EXCLUDED.total_flags,
            flags_last_7d         = EXCLUDED.flags_last_7d,
            last_flag_at          = EXCLUDED.last_flag_at,
            most_common_category  = EXCLUDED.most_common_category,
            risk_band             = EXCLUDED.risk_band,
            run_date              = EXCLUDED.run_date,
            updated_at            = NOW();
    """
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql, {
                    "uploader_id":           risk_row.get("uploader_id"),
                    "total_flags":           risk_row.get("total_flags", 0),
                    "flags_last_7d":         risk_row.get("flags_last_7d", 0),
                    "last_flag_at":          risk_row.get("last_flag_at"),
                    "most_common_category":  risk_row.get("most_common_category", "none"),
                    "risk_band":             risk_row.get("risk_band", "LOW"),
                    "run_date":              risk_row.get("run_date",
                                             datetime.now(timezone.utc).date()),
                })

        print(f"[AuditFlow DB] user_risk_scores upsert → "
              f"{risk_row.get('uploader_id')} ({risk_row.get('risk_band')})")

    finally:
        conn.close()


def upsert_user_risk_scores_batch(risk_rows: list[dict]) -> None:
    """Bulk upsert. Called after every PySpark ETL run."""
    if not risk_rows:
        return

    sql = """
        INSERT INTO user_risk_scores (
            uploader_id, total_flags, flags_last_7d,
            last_flag_at, most_common_category, risk_band,
            run_date, updated_at
        )
        VALUES (
            %(uploader_id)s, %(total_flags)s, %(flags_last_7d)s,
            %(last_flag_at)s, %(most_common_category)s, %(risk_band)s,
            %(run_date)s, NOW()
        )
        ON CONFLICT (uploader_id) DO UPDATE SET
            total_flags           = EXCLUDED.total_flags,
            flags_last_7d         = EXCLUDED.flags_last_7d,
            last_flag_at          = EXCLUDED.last_flag_at,
            most_common_category  = EXCLUDED.most_common_category,
            risk_band             = EXCLUDED.risk_band,
            run_date              = EXCLUDED.run_date,
            updated_at            = NOW();
    """
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                psycopg2.extras.execute_batch(cur, sql, risk_rows)

        print(f"[AuditFlow DB] Batch upsert: {len(risk_rows)} user risk scores written")

    finally:
        conn.close()


def fetch_high_risk_users() -> list[dict]:
    """Fetches all HIGH risk users — used by dashboard and PDF report."""
    sql = """
        SELECT * FROM user_risk_scores
        WHERE risk_band = 'HIGH'
        ORDER BY total_flags DESC;
    """
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()

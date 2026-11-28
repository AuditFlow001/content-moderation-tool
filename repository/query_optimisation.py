# AUD-19: Index verification and query timing — run against a live DB to audit perf.

import time

from repository.db import get_connection


def run_explain(cur, label: str, sql: str, params=None) -> None:
    print(f"\n{'─'*60}")
    print(f"Query: {label}")
    print(f"{'─'*60}")
    cur.execute(f"EXPLAIN ANALYZE {sql}", params)
    for row in cur.fetchall():
        print(f"  {row[0]}")


def run_timed(cur, label: str, sql: str, params=None) -> float:
    start = time.perf_counter()
    cur.execute(sql, params)
    rows = cur.fetchall()
    elapsed = (time.perf_counter() - start) * 1000
    print(f"\n  [{label}]")
    print(f"  Rows returned : {len(rows)}")
    print(f"  Time          : {elapsed:.2f} ms")
    return elapsed


def run_optimisation_checks():
    print("=== AUD-19: Indexes + Query Optimisation ===\n")

    conn = get_connection()
    cur  = conn.cursor()

    Q1 = """
        SELECT
            DATE_TRUNC('hour', uploaded_at) AS hour,
            verdict,
            COUNT(*) AS count
        FROM content_events
        WHERE uploaded_at >= NOW() - INTERVAL '7 days'
          AND verdict = 'FLAGGED'
        GROUP BY 1, 2
        ORDER BY 1;
    """
    print("=" * 60)
    print("QUERY 1: Flag volume over last 7 days (time-series chart)")
    print("=" * 60)
    run_explain(cur, "Flag volume time-series", Q1)
    run_timed(cur,   "Flag volume time-series", Q1)

    Q2 = """
        SELECT
            category,
            COUNT(*) FILTER (WHERE verdict = 'FLAGGED') AS flagged_count,
            COUNT(*) AS total_count,
            ROUND(
                COUNT(*) FILTER (WHERE verdict = 'FLAGGED')::NUMERIC
                / NULLIF(COUNT(*), 0) * 100, 2
            ) AS flag_rate_pct
        FROM content_events
        GROUP BY category
        ORDER BY flagged_count DESC;
    """
    print("\n" + "=" * 60)
    print("QUERY 2: Flag counts by category (bar chart)")
    print("=" * 60)
    run_explain(cur, "Flag counts by category", Q2)
    run_timed(cur,   "Flag counts by category", Q2)

    Q3 = """
        SELECT
            u.uploader_id, u.total_flags, u.flags_last_7d,
            u.most_common_category, u.risk_band, u.last_flag_at
        FROM user_risk_scores u
        WHERE u.risk_band = 'HIGH'
        ORDER BY u.total_flags DESC;
    """
    print("\n" + "=" * 60)
    print("QUERY 3: HIGH risk users (risk table)")
    print("=" * 60)
    run_explain(cur, "HIGH risk users", Q3)
    run_timed(cur,   "HIGH risk users", Q3)

    print("\n" + "=" * 60)
    print("INDEX SUMMARY")
    print("=" * 60)
    cur.execute("""
        SELECT
            t.relname  AS table_name,
            i.relname  AS index_name,
            a.attname  AS column_name,
            ix.indisunique AS is_unique
        FROM
            pg_class t
            JOIN pg_index ix   ON t.oid = ix.indrelid
            JOIN pg_class i    ON i.oid = ix.indexrelid
            JOIN pg_attribute a ON a.attrelid = t.oid
                AND a.attnum = ANY(ix.indkey)
        WHERE
            t.relname IN ('content_events', 'user_risk_scores', 'audit_reports')
            AND t.relkind = 'r'
        ORDER BY t.relname, i.relname;
    """)
    indexes = cur.fetchall()
    current_table = None
    for table, idx, col, unique in indexes:
        if table != current_table:
            print(f"\n  {table}")
            current_table = table
        print(f"    {'[UNIQUE]' if unique else '        '} {idx} → {col}")

    print("\n" + "=" * 60)
    print("TABLE ROW COUNTS")
    print("=" * 60)
    for table in ["content_events", "user_risk_scores", "audit_reports"]:
        cur.execute(f"SELECT COUNT(*) FROM {table};")
        count = cur.fetchone()[0]
        print(f"  {table:<30} {count:>6} rows")

    cur.close()
    conn.close()
    print("\n=== AUD-19 COMPLETE ===")


if __name__ == "__main__":
    run_optimisation_checks()

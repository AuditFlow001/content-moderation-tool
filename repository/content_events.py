from __future__ import annotations

import psycopg2.extras

from repository.db import get_connection


# ── Writes ────────────────────────────────────────────────────────────────────

def insert_content_event(verdict: dict) -> bool:
    """
    Inserts a single validated verdict dict into content_events.
    Idempotent — ON CONFLICT DO NOTHING on content_id.

    Returns True if inserted, False if already existed.
    """
    sql = """
        INSERT INTO content_events (
            content_id, s3_key, verdict, category,
            confidence, reasoning, action, source,
            uploader_id, file_type, file_size, uploaded_at
        )
        VALUES (
            %(content_id)s, %(s3_key)s, %(verdict)s, %(category)s,
            %(confidence)s, %(reasoning)s, %(action)s, %(source)s,
            %(uploader_id)s, %(file_type)s, %(file_size)s, %(uploaded_at)s
        )
        ON CONFLICT (content_id) DO NOTHING;
    """
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql, {
                    "content_id":  verdict.get("content_id"),
                    "s3_key":      verdict.get("s3_key"),
                    "verdict":     verdict.get("verdict"),
                    "category":    verdict.get("category", "none"),
                    "confidence":  verdict.get("confidence"),
                    "reasoning":   verdict.get("reasoning"),
                    "action":      verdict.get("action"),
                    "source":      verdict.get("source"),
                    "uploader_id": verdict.get("uploader_id"),
                    "file_type":   verdict.get("file_type"),
                    "file_size":   verdict.get("file_size"),
                    "uploaded_at": verdict.get("uploaded_at"),
                })
                inserted = cur.rowcount > 0

        print(f"[AuditFlow DB] content_events insert: "
              f"{'inserted' if inserted else 'already exists'} → {verdict.get('content_id')}")
        return inserted

    finally:
        conn.close()


def insert_content_events_batch(verdicts: list[dict]) -> int:
    """Bulk insert. Returns count of actually inserted rows."""
    if not verdicts:
        return 0

    sql = """
        INSERT INTO content_events (
            content_id, s3_key, verdict, category,
            confidence, reasoning, action, source,
            uploader_id, file_type, file_size, uploaded_at
        )
        VALUES (
            %(content_id)s, %(s3_key)s, %(verdict)s, %(category)s,
            %(confidence)s, %(reasoning)s, %(action)s, %(source)s,
            %(uploader_id)s, %(file_type)s, %(file_size)s, %(uploaded_at)s
        )
        ON CONFLICT (content_id) DO NOTHING;
    """
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                psycopg2.extras.execute_batch(cur, sql, verdicts)
                inserted = cur.rowcount

        print(f"[AuditFlow DB] Batch insert: {inserted}/{len(verdicts)} rows inserted")
        return inserted

    finally:
        conn.close()


# ── Reads ─────────────────────────────────────────────────────────────────────

def list_content_events(
    verdict: str | None = None,
    category: str | None = None,
    limit: int = 100,
) -> list[dict]:
    conditions = []
    params: list = []

    if verdict:
        conditions.append("verdict = %s")
        params.append(verdict.upper())

    if category:
        conditions.append("category = %s")
        params.append(category)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    sql = f"""
        SELECT
            id, content_id, s3_key, verdict, category, confidence,
            reasoning, action, source, uploader_id, file_type,
            file_size, uploaded_at, processed_at
        FROM content_events
        {where}
        ORDER BY uploaded_at DESC
        LIMIT %s;
    """
    params.append(limit)

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def get_content_event(content_id: str) -> dict | None:
    sql = """
        SELECT
            id, content_id, s3_key, verdict, category, confidence,
            reasoning, action, source, uploader_id, file_type,
            file_size, uploaded_at, processed_at
        FROM content_events
        WHERE content_id = %s;
    """
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, (content_id,))
            row = cur.fetchone()
            return dict(row) if row else None
    finally:
        conn.close()


# ── Updates ───────────────────────────────────────────────────────────────────

def submit_manual_review(content_id: str, reviewer_note: str = "") -> bool:
    """
    Marks a FLAGGED content item as REVIEW.
    Returns True if updated, False if not found or not FLAGGED.
    """
    sql = """
        UPDATE content_events
        SET verdict = 'REVIEW',
            action  = 'review',
            reasoning = CONCAT(reasoning, ' | Manual review requested: ', %s)
        WHERE content_id = %s
          AND verdict = 'FLAGGED'
        RETURNING id;
    """
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql, (reviewer_note or "no note", content_id))
                updated = cur.rowcount > 0
        return updated
    finally:
        conn.close()

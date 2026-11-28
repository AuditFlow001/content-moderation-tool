-- =============================================================================
-- AuditFlow Warehouse Schema
-- Run once to set up all three core tables.
-- Command: psql -U postgres -d auditflow -f etl/warehouse/schema.sql
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. content_events
-- Every verdict produced by the AuditFlow agent (AUD-11/AUD-12) lands here.
-- Source of truth for all ETL aggregations and dashboard queries.
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS content_events (
    id              SERIAL          PRIMARY KEY,
    content_id      VARCHAR(255)    NOT NULL UNIQUE,
    s3_key          VARCHAR(512)    NOT NULL,
    verdict         VARCHAR(10)     NOT NULL CHECK (verdict IN ('SAFE', 'FLAGGED', 'REVIEW')),
    category        VARCHAR(50)     NOT NULL DEFAULT 'none',
    confidence      NUMERIC(5, 4)   NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    reasoning       TEXT            NOT NULL,
    action          VARCHAR(10)     NOT NULL CHECK (action IN ('none', 'review', 'remove')),
    source          VARCHAR(15)     NOT NULL CHECK (source IN ('rekognition', 'gpt4o', 'system')),
    uploader_id     VARCHAR(255),
    file_type       VARCHAR(10),
    file_size       BIGINT,
    uploaded_at     TIMESTAMPTZ     NOT NULL,
    processed_at    TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    -- Human review outcome for REVIEW verdicts (AUD-25 false-positive rate).
    -- 'cleared' = reviewer found no violation (the agent's flag was a false positive).
    -- NULL = not yet reviewed.
    review_outcome  VARCHAR(10)     CHECK (review_outcome IN ('cleared', 'confirmed')),
    reviewed_at     TIMESTAMPTZ
);

-- Migration for databases created before AUD-25 (init scripts only run on an empty DB)
ALTER TABLE content_events
    ADD COLUMN IF NOT EXISTS review_outcome VARCHAR(10)
        CHECK (review_outcome IN ('cleared', 'confirmed')),
    ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;

-- Indexes for dashboard query patterns
CREATE INDEX IF NOT EXISTS idx_content_events_uploaded_at
    ON content_events (uploaded_at DESC);

CREATE INDEX IF NOT EXISTS idx_content_events_verdict
    ON content_events (verdict);

CREATE INDEX IF NOT EXISTS idx_content_events_category
    ON content_events (category);

CREATE INDEX IF NOT EXISTS idx_content_events_uploader_id
    ON content_events (uploader_id);

-- Composite index for time + verdict queries (most common dashboard pattern)
CREATE INDEX IF NOT EXISTS idx_content_events_uploaded_verdict
    ON content_events (uploaded_at DESC, verdict);


-- -----------------------------------------------------------------------------
-- 2. user_risk_scores
-- Per-user aggregated risk output from PySpark ETL (AUD-15).
-- Updated every hour by the scheduler. One row per user.
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS user_risk_scores (
    id                      SERIAL          PRIMARY KEY,
    uploader_id             VARCHAR(255)    NOT NULL UNIQUE,
    total_flags             INTEGER         NOT NULL DEFAULT 0,
    flags_last_7d           INTEGER         NOT NULL DEFAULT 0,
    last_flag_at            TIMESTAMPTZ,
    most_common_category    VARCHAR(50),
    risk_band               VARCHAR(10)     NOT NULL CHECK (risk_band IN ('LOW', 'MEDIUM', 'HIGH')),
    run_date                DATE            NOT NULL DEFAULT CURRENT_DATE,
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_user_risk_scores_risk_band
    ON user_risk_scores (risk_band);

CREATE INDEX IF NOT EXISTS idx_user_risk_scores_uploader_id
    ON user_risk_scores (uploader_id);

CREATE INDEX IF NOT EXISTS idx_user_risk_scores_total_flags
    ON user_risk_scores (total_flags DESC);


-- -----------------------------------------------------------------------------
-- 3. audit_reports
-- Pre-generated compliance snapshots (weekly/monthly).
-- Written by AUD-20, read by Person 3's PDF generator (AUD-26).
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS audit_reports (
    id                  SERIAL          PRIMARY KEY,
    report_type         VARCHAR(10)     NOT NULL CHECK (report_type IN ('weekly', 'monthly')),
    period_start        DATE            NOT NULL,
    period_end          DATE            NOT NULL,

    -- Summary stats
    total_content       INTEGER         NOT NULL DEFAULT 0,
    total_flagged       INTEGER         NOT NULL DEFAULT 0,
    total_reviewed      INTEGER         NOT NULL DEFAULT 0,
    total_safe          INTEGER         NOT NULL DEFAULT 0,
    flag_rate_pct       NUMERIC(5, 2)   NOT NULL DEFAULT 0.0,

    -- Top categories (stored as JSON array)
    top_categories      JSONB,

    -- High risk users count
    high_risk_users     INTEGER         NOT NULL DEFAULT 0,

    -- PDF file path (written by AUD-27)
    pdf_path            VARCHAR(512),

    -- Metadata
    generated_at        TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    generated_by        VARCHAR(50)     NOT NULL DEFAULT 'scheduler'
);

CREATE INDEX IF NOT EXISTS idx_audit_reports_period
    ON audit_reports (report_type, period_start DESC);

CREATE INDEX IF NOT EXISTS idx_audit_reports_generated_at
    ON audit_reports (generated_at DESC);


-- =============================================================================
-- Verify all tables created
-- =============================================================================
SELECT
    table_name,
    (SELECT COUNT(*) FROM information_schema.columns
     WHERE table_name = t.table_name
     AND table_schema = 'public') AS column_count
FROM information_schema.tables t
WHERE table_schema = 'public'
  AND table_name IN ('content_events', 'user_risk_scores', 'audit_reports')
ORDER BY table_name;

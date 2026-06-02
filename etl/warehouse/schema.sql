-- content_events, flag_aggregates, user_risk_scores tables

CREATE TABLE IF NOT EXISTS content_events (
    id          SERIAL PRIMARY KEY,
    content_id  TEXT NOT NULL,
    s3_key      TEXT,
    uploader_id TEXT,
    verdict     TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS flag_aggregates (
    id         SERIAL PRIMARY KEY,
    category   TEXT,
    flag_count INT,
    flag_rate  FLOAT,
    window_start TIMESTAMPTZ,
    window_end   TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS user_risk_scores (
    id          SERIAL PRIMARY KEY,
    uploader_id TEXT UNIQUE,
    risk_band   TEXT,
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

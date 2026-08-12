# AuditFlow — Project Architecture

## Overview

AuditFlow is a production-grade multimodal content moderation pipeline. It automatically ingests uploaded videos and images, runs them through an AI moderation agent, logs every decision to a data warehouse, and generates compliance audit reports for a compliance team.

---

## Layer Diagram

```
                        ┌─────────────────────────┐
                        │   AWS S3 (raw media)     │
                        │   S3 event → Lambda      │
                        │   Lambda → SQS Queue     │
                        └────────────┬────────────┘
                                     │ SQS message
                                     ▼
                        ┌─────────────────────────┐
                        │      workers/            │
                        │   agent_worker.py        │  ← SQS polling loop
                        └────────────┬────────────┘
                                     │ calls
                                     ▼
                        ┌─────────────────────────┐
                        │      moderation/         │
                        │   engine.py              │  ← orchestrates tools
                        │   tools/frame_extractor  │  ← OpenCV keyframes
                        │   tools/rekognition      │  ← AWS Rekognition
                        │   tools/vision           │  ← GPT-4o Vision
                        └────────────┬────────────┘
                                     │ VerdictSchema
                                     ▼
                        ┌─────────────────────────┐
                        │      repository/         │
                        │   content_events.py      │  ← insert/fetch verdicts
                        │   user_risk_scores.py    │  ← upsert risk scores
                        │   audit_reports.py       │  ← insert/fetch reports
                        │   db.py                  │  ← single DB connection
                        └────────────┬────────────┘
                                     │ SQL (PostgreSQL)
                                     ▼
                        ┌─────────────────────────┐
                        │   PostgreSQL Warehouse   │
                        │   content_events         │
                        │   user_risk_scores       │
                        │   audit_reports          │
                        └──────┬──────────┬───────┘
                               │          │
               ┌───────────────┘          └──────────────────┐
               │ PySpark reads                  queries       │
               ▼                                             ▼
  ┌─────────────────────────┐              ┌─────────────────────────┐
  │       etl/              │              │  api/ + dashboard/       │
  │  spark_job.py           │              │  FastAPI REST routes     │
  │  transforms/            │              │  Streamlit dashboard     │
  │  scheduler.py           │              │  reporting/ PDF + cron   │
  └─────────────────────────┘              └─────────────────────────┘
```

---

## Dependency Rules

The architecture enforces strict one-way dependencies. Inner layers know nothing about outer layers.

```
domain/         zero project imports — pure Python types and constants
    ↑
moderation/     imports domain/ only
    ↑
repository/     imports domain/ only
    ↑
workers/        imports moderation/ + repository/ + config/
etl/            imports repository/ (via db_writer) + config/
reporting/      imports repository/ + config/
api/            imports repository/ + domain/ + config/
dashboard/      imports repository/ + config/
config/         imports nothing from this project
```

---

## Directory Reference

### `domain/`
The innermost layer. Zero external project dependencies. Contains the types and constants that the entire system agrees on.

| File | Purpose |
|---|---|
| `verdict.py` | `VerdictSchema` — Pydantic model; the hard contract between the agent and the data layer. Validates every verdict before it touches the DB. Literal constraints on `verdict` (`SAFE`/`FLAGGED`/`REVIEW`), `action` (`none`/`review`/`remove`), `source` (`rekognition`/`gpt4o`/`system`). |
| `constants.py` | `CONFIDENCE_THRESHOLD = 0.75`, verdict types, violation categories. |

---

### `moderation/`
The AI agent bounded context. Runs Rekognition first (cheap), escalates to GPT-4o only when confidence is below threshold.

| File | Purpose |
|---|---|
| `engine.py` | Central orchestrator (`run_agent()`). Calls frame_extractor → rekognition → (if needed) vision. Builds and returns a validated `VerdictSchema`. |
| `tools/frame_extractor.py` | Downloads video/image from S3. For videos: extracts one keyframe every N seconds via OpenCV. For images: direct base64 encode. Returns `list[str]` of base64 frames. |
| `tools/rekognition.py` | Calls AWS Rekognition `detect_moderation_labels`. Returns the highest-confidence label, mapped to an AuditFlow category, normalised to 0–1 confidence. |
| `tools/vision.py` | GPT-4o Vision via OpenAI SDK. Sends up to 4 frames with `detail:low` (cost control). Parses strict JSON response into a verdict dict. Returns `REVIEW` on any parse error. |

**Routing logic in `engine.py`:**
```
confidence >= 0.75  →  trust Rekognition  →  emit verdict directly
confidence <  0.75  →  escalate to GPT-4o →  use GPT-4o verdict
```

---

### `repository/`
The only layer that touches the database. All other layers that need data go through here — never directly to the DB.

| File | Purpose |
|---|---|
| `db.py` | `get_connection()` — single psycopg2 connection factory. Reads `DB_HOST/PORT/NAME/USER/PASS` from env. |
| `content_events.py` | `insert_content_event()`, `insert_content_events_batch()` — write verdicts. `list_content_events()`, `get_content_event()` — read with filters. `submit_manual_review()` — escalate FLAGGED → REVIEW. |
| `user_risk_scores.py` | `upsert_user_risk_score()`, `upsert_user_risk_scores_batch()` — ON CONFLICT DO UPDATE. `fetch_high_risk_users()` — returns HIGH band users. |
| `audit_reports.py` | `compute_period_stats()` — queries content_events + user_risk_scores for a date range. `insert_audit_report()` — computes stats and inserts one row. `fetch_latest_reports()`, `fetch_report_by_id()` — read. `update_pdf_path()` — writes PDF path back after generation. |
| `schema.sql` | DDL for all three tables with indexes. Run once: `psql -U postgres -d auditflow -f repository/schema.sql` |
| `seed_data.py` | Generates 500 mock `content_events` + 10 `user_risk_scores` for local dev. Run: `python -m repository.seed_data` |
| `query_optimisation.py` | `EXPLAIN ANALYZE` runner for the three key dashboard queries. Used to verify indexes after schema changes. |

---

### `etl/`
PySpark batch transforms. Reads `content_events` from PostgreSQL, computes aggregations, writes results as Parquet. Runs hourly via APScheduler.

| File | Purpose |
|---|---|
| `spark_job.py` | `run_etl()` — initialises SparkSession, reads `content_events` via JDBC, calls transforms, writes output. |
| `scheduler.py` | APScheduler `BlockingScheduler` — fires `run_etl()` every hour at `:00`. Run as a dedicated process or container. |
| `transforms/flag_rate_aggregator.py` | Computes: flag counts by category, flag rate % by category, hourly flag counts, daily flag counts. Returns dict of DataFrames. |
| `transforms/user_risk_scorer.py` | Computes per-user: total flags (all time), flags in last 7 days, most common category. Assigns risk band: `LOW` (<2 flags) / `MEDIUM` (2–4) / `HIGH` (5+). |
| `transforms/db_writer.py` | Writes DataFrames to partitioned Parquet (`etl/output/parquet/`). Can also write to PostgreSQL via JDBC. |

---

### `reporting/`
Audit report generation. Computes compliance snapshots and renders them as PDFs.

| File | Purpose |
|---|---|
| `audit_pipeline.py` | `generate_weekly_report()` — 7-day window ending today. `generate_monthly_report()` — current calendar month. Both call `repository.audit_reports.insert_audit_report()` and return the new report id. |
| `pdf_generator.py` | `generate_pdf(report_id)` — reads from `audit_reports` table, renders a styled A4 PDF via ReportLab. Outputs to `PDF_OUTPUT_DIR` (default: `reports/pdf/`). `generate_latest_pdf()` — shortcut for the most recent report. |
| `scheduler.py` | APScheduler cron: weekly every Monday 09:00, monthly every 1st 09:00. Each run: generates report → generates PDF → updates `pdf_path` in the DB. |

---

### `api/`
FastAPI HTTP interface. Thin layer — delegates all data access to `repository/`.

| File | Purpose |
|---|---|
| `main.py` | FastAPI app init, router registration. |
| `routes/health.py` | `GET /` and `GET /health` — liveness probes. |
| `routes/content.py` | `GET /content` — list events with verdict/category filters. `GET /content/{id}` — single event. `POST /content/{id}/review` — trigger manual review. |

---

### `dashboard/`
Streamlit multi-page monitoring dashboard. Reads directly from PostgreSQL via `repository.db`.

| File | Purpose |
|---|---|
| `app.py` | Entry point. Sidebar navigation between three pages. |
| `pages/overview.py` | KPI metrics (total/flagged/review/safe/flag rate %), daily trend line chart, flag rate by category bar chart, verdict source breakdown. |
| `pages/content_log.py` | Filterable table of `content_events` with verdict/category filters. Inline record inspector. |
| `pages/user_risk.py` | Risk band KPIs, risk score leaderboard with band filter, per-user content history drilldown. |

---

### `workers/`
Long-running background processes.

| File | Purpose |
|---|---|
| `agent_worker.py` | SQS polling loop. Long-polls `auditflow-queue` (20s wait), calls `moderation.engine.run_agent()`, inserts verdict via `repository.content_events.insert_content_event()`. Deletes message on success; leaves failed messages for DLQ retry (max 3 receives). |

---

### `config/`
Centralised settings and logging. No project-level imports.

| File | Purpose |
|---|---|
| `settings.py` | Loads `.env` via `python-dotenv`. Exports `AWS_REGION`, `RAW_MEDIA_BUCKET`, `DATABASE_URL`, `OPENAI_API_KEY`, `CONFIDENCE_THRESHOLD`. |
| `logging.py` | `get_logger(name)` — returns a JSON-formatted `logging.Logger`. Used by `workers/agent_worker.py`. |

---

## Data Warehouse Schema

### `content_events`
One row per moderated content item. Written by `workers/agent_worker.py` after every `run_agent()` call.

| Column | Type | Notes |
|---|---|---|
| `content_id` | VARCHAR UNIQUE | Deduplication key — ON CONFLICT DO NOTHING |
| `s3_key` | VARCHAR | Object key in `auditflow-raw-media` |
| `verdict` | VARCHAR CHECK | `SAFE` / `FLAGGED` / `REVIEW` |
| `category` | VARCHAR | `nudity` / `violence` / `hate_speech` / `drugs` / `other` / `none` |
| `confidence` | NUMERIC(5,4) | 0.0–1.0 |
| `action` | VARCHAR CHECK | `none` / `review` / `remove` |
| `source` | VARCHAR CHECK | `rekognition` / `gpt4o` / `system` |
| `uploader_id` | VARCHAR | User who uploaded the content |
| `uploaded_at` | TIMESTAMPTZ | Original upload time |
| `processed_at` | TIMESTAMPTZ | Agent processing time (DEFAULT NOW()) |

Indexes: `uploaded_at DESC`, `verdict`, `category`, `uploader_id`, composite `(uploaded_at DESC, verdict)`.

### `user_risk_scores`
One row per uploader. Upserted by PySpark ETL every hour.

| Column | Type | Notes |
|---|---|---|
| `uploader_id` | VARCHAR UNIQUE | ON CONFLICT DO UPDATE |
| `total_flags` | INTEGER | All-time FLAGGED count |
| `flags_last_7d` | INTEGER | Rolling 7-day FLAGGED count |
| `most_common_category` | VARCHAR | Top violation category |
| `risk_band` | VARCHAR CHECK | `LOW` / `MEDIUM` / `HIGH` |
| `run_date` | DATE | Date of last ETL run |

Thresholds: `total_flags >= 5` → HIGH, `>= 2` → MEDIUM, else LOW.

### `audit_reports`
One row per generated compliance report.

| Column | Type | Notes |
|---|---|---|
| `report_type` | VARCHAR CHECK | `weekly` / `monthly` |
| `period_start` / `period_end` | DATE | Reporting window |
| `total_content` / `total_flagged` / `total_reviewed` / `total_safe` | INTEGER | Verdict counts for period |
| `flag_rate_pct` | NUMERIC(5,2) | `total_flagged / total_content * 100` |
| `top_categories` | JSONB | Array of `{category, flag_count}` — top 3 |
| `high_risk_users` | INTEGER | HIGH band user count at report time |
| `pdf_path` | VARCHAR | Written by `reporting/pdf_generator.py` after generation |
| `generated_by` | VARCHAR | `scheduler` or `manual` |

---

## Docker Services

Each service maps to exactly one layer:

| Service | Dockerfile | Entry point | Copies |
|---|---|---|---|
| `postgres` | official image | — | mounts `repository/schema.sql` as init script |
| `agent` | `Dockerfile.agent` | `python -m workers.agent_worker` | `config/`, `domain/`, `moderation/`, `repository/`, `workers/` |
| `api` | `Dockerfile.api` | `uvicorn api.main:app` | `config/`, `domain/`, `repository/`, `api/` |
| `etl` | `Dockerfile.etl` | `python -m etl.scheduler` | `config/`, `repository/`, `etl/` |
| `dashboard` | `Dockerfile.dashboard` | `streamlit run dashboard/app.py` | `config/`, `repository/`, `reporting/`, `dashboard/` |

---

## Key Design Decisions

| Decision | Rationale |
|---|---|
| **0.75 confidence threshold** | Fixed routing boundary: Rekognition (fast/cheap) handles high-confidence detections; GPT-4o Vision handles ambiguous cases. Treat as a business rule — don't change without explicit decision. |
| **Cheap scan first** | Rekognition is called on every item; GPT-4o only on escalations. Preserves cost efficiency at scale. |
| **`VerdictSchema` as the hard contract** | All verdict values (`SAFE`/`FLAGGED`/`REVIEW`, `action`, `source`) are Pydantic `Literal` types. Downstream code trusts it; adding new values requires deliberate schema update. |
| **`repository/` as the single DB layer** | No other layer imports psycopg2 or calls SQL directly. This was the biggest structural problem in the original codebase — `etl/warehouse/`, `services/`, and `agent/agent.py` all had independent DB access. |
| **SQS decouples ingestion from agent** | Agent is a poller, not a synchronous callee. `auditflow-dlq` catches messages after 3 failed receives. Agent is idempotent — `ON CONFLICT DO NOTHING` on `content_id`. |
| **`detail:low` on GPT-4o Vision** | Token-cost control. Acceptable because GPT-4o only runs on already-escalated, low-confidence content where Rekognition was uncertain. |
| **AWS_REGION is a reserved Lambda env var** | Cannot be set manually in Lambda config — only read it from `os.environ`. |

---

## Running Locally

```bash
# 1. Start PostgreSQL and apply schema
docker-compose up postgres -d

# 2. Seed dev data
python -m repository.seed_data

# 3. Run the agent worker (polls SQS)
python -m workers.agent_worker

# 4. Run the ETL job (one-shot)
python -m etl.spark_job

# 5. Start the API
uvicorn api.main:app --reload

# 6. Start the dashboard
streamlit run dashboard/app.py

# 7. Generate an audit report + PDF
python -m reporting.audit_pipeline    # or call generate_weekly_report()
python -m reporting.pdf_generator     # generates PDF for latest report

# 8. Start the report scheduler (weekly + monthly cron)
python -m reporting.scheduler
```

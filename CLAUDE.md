# CLAUDE.md — AuditFlow

This file is the single source of truth for the **AuditFlow** project. Read it before making any change so that suggestions, code, and commits stay consistent with the architecture, conventions, and ownership boundaries already established. It is intentionally general — it describes the whole system and how the pieces fit, not one person's slice of it.

---

## 1. What AuditFlow Is

**AuditFlow** is a production-grade, multimodal **content moderation pipeline** — the kind of system platforms like YouTube or Instagram actually run. It:

1. Automatically ingests uploaded **videos and images**.
2. Runs them through an **AI moderation agent** that detects policy-violating content.
3. **Logs every decision** to a data warehouse.
4. **Generates compliance audit reports** (weekly / monthly PDFs) for a compliance team.

It's built to be shaped like a real production system — typed, validated, queued, logged, scheduled, dashboarded — not a throwaway script.

- **Project name:** started as a prototype called **Vigil**; the team chose **AuditFlow** as the final name (which makes the `AUD-` ticket prefix a natural fit).
- **Ticket system:** Linear — workspace `auditflowlens`. Tickets run **AUD-5 → AUD-27** across three labels: `Infra`, `Data Engg`, `DevOps`.
- **Cloud region:** all AWS services live in **us-east-1 (N. Virginia)**.
- **Local dev:** developers work **locally** (AWS CLI + credentials configured on the machine), **not** in CloudShell — keep setup docs local-tooling oriented.

---

## 2. System Design — Five Layers

Data flows top-to-bottom through five layers. Each arrow is a real handoff with a defined contract.

```
┌─────────────────────────────────────────────────────────────┐
│ [1] INGESTION                                                │
│     AWS S3 (raw media)  --event-->  AWS Lambda (trigger +    │
│     metadata)  --invoke-->  SQS Queue (async decoupling)     │
└─────────────────────────────────────────────────────────────┘
                              │  (message)
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ [2] MULTIMODAL AGENT (core)                                  │
│     Frame Extractor (OpenCV — keyframes / N sec)             │
│        ──►  Rekognition scan (labels: nudity, violence…)     │
│        ──►  Vision deep check (GPT-4o — context reasoning)   │
│     Agent Decision Engine:                                   │
│        low-conf  → escalate to GPT-4o                        │
│        high-conf → direct verdict                            │
│     Output: verdict · category · confidence · action ·       │
│             reasoning                                        │
│     Cost-optimised: cheap scan first, expensive LLM only     │
│     when needed                                              │
└─────────────────────────────────────────────────────────────┘
                              │  (decisions)
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ [3] ETL / TRANSFORM                                          │
│     PySpark batch job (hourly aggregation — flag rates,      │
│     user patterns)                                           │
│        ──►  Schema enrichment (partition by date/category,   │
│             user risk scoring)                               │
└─────────────────────────────────────────────────────────────┘
                              │  (write)
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ [4] DATA WAREHOUSE (PostgreSQL / Redshift)                   │
│     content_events     — raw moderation decisions            │
│     user_risk_scores   — per-user aggregated risk            │
│     audit_reports      — compliance snapshots (wk/mo PDFs)   │
└─────────────────────────────────────────────────────────────┘
                              │  (query)
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ [5] ANALYTICS & REPORTING                                    │
│     Streamlit dashboard (flag volume, category breakdown,    │
│     false-positive rate, trends)                             │
│        ──►  PDF audit reports (auto-generated weekly/monthly,│
│             compliance-team delivery)                        │
└─────────────────────────────────────────────────────────────┘
```

A full **interactive system design diagram** (clickable components) also exists as a project artifact.

---

## 3. Team Structure & Ownership

Three people, clean layer ownership. Don't cross-edit someone else's layer without coordinating.

| Person | Domain | Owns | Tickets | Timeline |
|---|---|---|---|---|
| **Person 1 (Priyanshu — me)** | Cloud + AI | S3/Lambda ingestion, SQS queue, the entire multimodal agent | `AUD-5 → AUD-12` (`Infra`) | Weeks 1–2 |
| **Person 2** | Data Engineering | PySpark ETL, PostgreSQL schema, aggregation logic, user risk scoring | `AUD-13 → AUD-20` (`Data Engg`) | Week 3 |
| **Person 3** | DevOps + Frontend | Docker, CI/CD, Streamlit dashboard, PDF report generator | `AUD-21 → AUD-27` (`DevOps`) | Weeks 1–2 (parallel) + Week 4 |

### Friday KT rule
Every **Friday** has a **Knowledge Transfer (KT)** session: the week's owner teaches the other two, **and each of the other two makes one real commit touching that week's layer**. This deliberately prevents siloing — everyone has hands in every part of the stack even though tickets are assigned per person.

---

## 4. Ticket Map (AUD-5 → AUD-27)

23 tickets across three labels. Person 1's track (AUD-5→12) is **complete**; AUD-13→27 is the active frontier.

### `Infra` — Person 1 (AUD-5 → AUD-12) — ✅ COMPLETE

| Ticket | Scope |
|---|---|
| **AUD-5** | AWS S3 bucket setup + IAM policies |
| **AUD-6** | SQS queues + Lambda function + S3 event triggers |
| **AUD-7** | Hardened Lambda→SQS payload contract |
| **AUD-8** | Frame extraction tool (OpenCV keyframes) |
| **AUD-9** | Rekognition moderation-label tool |
| **AUD-10** | GPT-4o Vision escalation tool |
| **AUD-11** | Decision engine (central orchestrator) |
| **AUD-12** | Verdict JSON output schema (Pydantic validation) |

Detail on each is in §5.

### `Data Engg` — Person 2 (AUD-13 → AUD-20)

| Ticket | Scope |
|---|---|
| **AUD-13** | PySpark batch-job skeleton + scheduler |
| **AUD-14 → AUD-19** | ETL build-out: hourly aggregation (flag rates, user patterns), schema enrichment, partitioning by date/category, `content_events` load, user risk scoring → `user_risk_scores` |
| **AUD-20** | `audit_reports` table insert pipeline |

> AUD-14→19 titles are described by scope here rather than quoted verbatim from Linear — confirm exact titles in the `auditflowlens` workspace before referencing them in commits.

### `DevOps` — Person 3 (AUD-21 → AUD-27)

| Ticket | Scope |
|---|---|
| **AUD-21** | Docker + docker-compose setup |
| **AUD-22 → AUD-26** | CI/CD pipeline, Streamlit dashboard (flag volume, category breakdown, false-positive rate, trends), PDF report generator |
| **AUD-27** | Automated report cron delivery |

> AUD-22→26 titles are described by scope — confirm exact titles in Linear before referencing.

---

## 5. Agent Layer — Implementation Detail (Person 1, complete)

The multimodal agent is the heart of the system. Key files and design:

| Ticket | File | What it does |
|---|---|---|
| AUD-5 | — | S3 buckets `auditflow-raw-media`, `auditflow-processed`; IAM role `auditflow-lambda-role` |
| AUD-6 | `lambda_handler.py` | SQS `auditflow-queue` + `auditflow-dlq` (max receives = 3); Lambda `auditflow-lambda` (Python 3.11); S3 triggers for `.mp4`, `.jpg`, `.png` |
| AUD-7 | — | Payload contract: `content_id`, `s3_key`, `bucket`, `file_type`, `file_size`, `uploaded_at` |
| AUD-8 | `agent/tools/frame_extractor.py` | OpenCV (`opencv-python-headless`) — base64 keyframes from video at configurable intervals; images take a direct base64 path |
| AUD-9 | `agent/tools/rekognition_tool.py` | Rekognition `detect_moderation_labels`; returns highest-confidence violation; **0.75** confidence threshold for routing |
| AUD-10 | `agent/tools/vision_tool.py` | GPT-4o Vision via official OpenAI Python SDK; strict JSON-only system prompt; `detail:low` for token-cost control |
| AUD-11 | `agent/core/decision_engine.py` | Orchestrator — Rekognition first; escalate to GPT-4o when confidence < 0.75; emits `verdict`, `action`, `source`, `reasoning` |
| AUD-12 | `agent/core/schemas.py` | Pydantic `VerdictSchema`; `Literal` constraints on `verdict`/`action`/`source`; validates all `run_agent()` output before it reaches the data layer |
| — | `agent.py` | SQS polling loop that drives the agent |

---

## 6. Data Warehouse Schema

Three core tables (PostgreSQL / Redshift):

### `content_events` — raw moderation decisions (one row per moderated item)
Key columns: `content_id`, `verdict`, `category`, `uploaded_at`, plus confidence/score. This is what the agent produces and the ETL loads.

### `user_risk_scores` — per-user aggregated risk (computed by ETL)
Key columns: `run_date`, `risk_band` (`HIGH` / …), `repeat_flags`. Produced by the PySpark user-risk-scoring step.

### `audit_reports` — compliance snapshots (one row per generated report)
Columns: `id`, `report_type` (`weekly`/`monthly`), `period_start`, `period_end`, `total_content`, `total_flagged`, `total_reviewed`, `total_safe`, `flag_rate_pct`, `top_categories` (JSON), `high_risk_users`, `pdf_path`, `generated_by` (`scheduler`/`manual`), `generated_at`.

The reporting pipeline (`etl/warehouse/audit_report_pipeline.py`) computes period stats from `content_events` + `user_risk_scores` and inserts a row into `audit_reports`; the PDF generator (AUD-26/27) later fills `pdf_path`.

---

## 7. Key Technical Decisions & Learnings (don't relitigate)

- **`AWS_REGION` is a reserved Lambda env var** — cannot be set manually; only read it in code (`os.environ["AWS_REGION"]`). (Corrected during AUD-6.)
- **0.75 confidence threshold** is the fixed routing boundary: Rekognition (fast/cheap) handles confident detections; GPT-4o Vision (slower/costlier, better on ambiguity) handles anything below it. It's a tuned business rule — don't change it casually.
- **Verdict values are a closed set:** `SAFE`, `FLAGGED`, `REVIEW` — enforced with Pydantic `Literal` types, not free-form strings.
- **`detail:low` on GPT-4o Vision** is intentional token-cost control, acceptable because that path only runs on already-escalated, low-confidence cases.
- **Cost model:** cheap scan first, expensive LLM only when needed. Preserve this principle in any agent changes.
- **`VerdictSchema` (AUD-12) is the hard boundary** between the agent and the data layer. Downstream code should trust it, not re-validate; new verdict/action/source values require a deliberate update to the `Literal` constraints.
- **SQS decouples ingestion from the agent** — the agent is a poller, not a synchronous callee. Keep it idempotent; `auditflow-dlq` catches messages after 3 failed receives.

---

## 8. Tech Stack

| Category | Tools |
|---|---|
| Cloud | AWS — S3, Lambda (Python 3.11), SQS, Rekognition, IAM — all `us-east-1` |
| AI / ML | GPT-4o Vision (official OpenAI Python SDK), AWS Rekognition |
| Python libs | `opencv-python-headless`, `pydantic`, `psycopg2` |
| Data / ETL | PySpark (hourly batch), PostgreSQL / Redshift |
| Frontend / reporting | Streamlit, APScheduler (cron PDF generation), PDF generator |
| DevOps | Docker + docker-compose, CI/CD |
| Ticketing | Linear (`auditflowlens`), prefix `AUD-` |
| Docs | `README.md` (architecture, AWS provisioning, code reference, ticket table), `GLOSSARY.md` (per-layer terms + analogies + snippets), interactive system-design diagram |

---

## 9. Conventions for Claude Code Sessions

- Reference the ticket number (`AUD-N`) in every commit and PR title for traceability.
- Stay within your layer's file boundaries (`agent/tools/`, `agent/core/`, `etl/`, dashboard/) unless doing a deliberate cross-layer integration task.
- Honor the **`VerdictSchema`** contract as the interface between the agent and everything downstream.
- Keep the **0.75** escalation threshold and the **cheap-scan-first** cost model unless there's an explicit decision to change them.
- Assume **local AWS CLI** setup (`us-east-1`) — don't write CloudShell-specific steps.
- Remember the **Friday KT** rule — after a layer lands, the other two members each commit once to it.

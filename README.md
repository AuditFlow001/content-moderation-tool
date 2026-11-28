# AuditFlow

AuditFlow is an AI-powered content moderation pipeline. It automatically analyzes images and videos uploaded to AWS S3, uses a multimodal AI agent to decide whether content is safe or should be flagged, stores results in a database, and surfaces everything in a Next.js web console.

**What it does end-to-end:**

```
User uploads media → S3 storage → Lambda trigger → AI agent reviews content
    → verdict stored in PostgreSQL → PySpark ETL aggregates stats
    → Next.js console shows results + PDF reports
```

---

## Tech Stack

| Layer | Technology | What it does |
|---|---|---|
| Storage | AWS S3 | Stores uploaded media files |
| Trigger | AWS Lambda + SQS | Fires when a new file lands in S3 |
| Backend API | FastAPI | Receives requests, coordinates the agent |
| AI Agent | OpenAI + AWS Rekognition | Analyzes images/video frames for violations |
| Database | PostgreSQL | Stores verdicts, user records, content logs |
| ETL | PySpark | Batch job that aggregates moderation stats |
| Frontend | Next.js (React, Tailwind, Recharts) | Landing page + single-page console: upload, overview, content log, PDF reports |
| DevOps | Docker + GitHub Actions | Containerized deployment, CI/CD |

---

## Prerequisites

Before you begin, make sure you have the following installed:

- **Python 3.10+** — [Download here](https://www.python.org/downloads/)
- **Node.js 20+** — [Download here](https://nodejs.org/) (for the Next.js frontend)
- **PostgreSQL** — [Download here](https://www.postgresql.org/download/) (or run it via Docker — see below)
- **Docker** *(optional, but recommended)* — [Download here](https://www.docker.com/products/docker-desktop/)
- **AWS account** with S3, Lambda, SQS, and Rekognition access
- **OpenAI API key** — [Get one here](https://platform.openai.com/api-keys)

---

## Getting Started

### 1. Clone the repo

```bash
git clone <your-repo-url>
cd auditflow
```

### 2. Install dependencies

```bash
make install
```

This runs `pip install -r requirements.txt` (FastAPI, PySpark, etc.) and `npm install` in `frontend/`.

### 3. Set up environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
# AWS credentials (from your AWS console → IAM → Access Keys)
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_key_here
AWS_SECRET_ACCESS_KEY=your_secret_here

# S3 bucket names (create these in your AWS account)
RAW_MEDIA_BUCKET=auditflow-raw-media
PROCESSED_BUCKET=auditflow-processed

# PostgreSQL connection string
# Format: postgresql://user:password@host:port/database
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/auditflow

# OpenAI API key
OPENAI_API_KEY=your_openai_key_here

# Internal settings (leave these as-is to start)
AGENT_HOST=http://localhost:8000
CONFIDENCE_THRESHOLD=0.75
```

### 4. Start the app

```bash
make run
```

This starts both the backend and frontend at the same time:

| Service | URL |
|---|---|
| FastAPI backend | http://localhost:8000 |
| API docs (interactive) | http://localhost:8000/docs |
| Web console (Next.js) | http://localhost:3000 |

---

## Running Services Separately

If you only want to run one part at a time:

```bash
make run-backend     # starts only the FastAPI server on port 8000
make run-frontend    # starts only the Next.js frontend on port 3000
```

---

## Running with Docker (Easiest Option)

If you have Docker installed, you can spin up everything — including PostgreSQL — in one command with no manual setup:

```bash
make docker-up
```

To stop everything:

```bash
make docker-down
```

---

## Running Tests

```bash
make test
```

Runs the test suites for the ingestion layer, AI agent, and ETL pipeline.

---

## Project Structure

```
auditflow/
│
├── shared/              # Config, logger, constants shared across all modules
│
├── agent/               # The AI decision engine
│   ├── agent.py         # Main agent logic (orchestrates tools)
│   ├── core/            # Decision engine + data schemas
│   └── tools/           # Vision (OpenAI), Rekognition, frame extractor
│
├── api/                 # FastAPI backend
│   ├── main.py          # App entry point
│   └── routes/          # Endpoints: /content, /users, /health
│
├── ingestion/           # AWS ingestion layer
│   ├── lambda/          # Lambda function triggered by S3 uploads
│   └── infra/           # S3, SQS setup scripts + IAM policy
│
├── etl/                 # PySpark batch pipeline
│   ├── spark_job.py     # Main Spark job entry point
│   └── transforms/      # Aggregations: flag rates, user risk scores, trends
│
├── frontend/            # Next.js app: landing page + single-page console
│   ├── app/             # Root page + /api proxy to FastAPI
│   ├── components/      # Landing, console (upload, overview, content log, reports)
│   └── lib/api.ts       # Typed API client
│
├── services/            # Business logic (content, user, verdict services)
├── devops/              # Dockerfiles for each service
├── docker-compose.yml   # Orchestrates all containers
├── Makefile             # Shortcut commands (install, run, test, docker)
└── requirements.txt     # Python dependencies
```

---

## How the Pipeline Works

1. **Upload** — A media file (image or video) is uploaded to the S3 `RAW_MEDIA_BUCKET`.
2. **Trigger** — An SQS message fires, which invokes the Lambda function.
3. **Ingestion** — Lambda extracts metadata and sends the content to the FastAPI backend.
4. **AI Review** — The agent uses OpenAI's vision model and AWS Rekognition to analyze the content and produce a verdict (safe / flagged + confidence score).
5. **Storage** — The verdict and metadata are written to PostgreSQL.
6. **ETL** — A PySpark job runs on a schedule to aggregate violation rates, user risk scores, and content trends.
7. **Console** — The Next.js console reads from the FastAPI `/console` endpoints and displays results in real time. PDF reports can be generated on demand or on a schedule.

---

## Common Issues

**`make run` fails immediately**
Make sure PostgreSQL is running and your `DATABASE_URL` in `.env` is correct. If you'd rather skip manual DB setup, use `make docker-up` instead.

**OpenAI or Rekognition errors**
Double-check that your `OPENAI_API_KEY` and AWS credentials in `.env` are valid and have the necessary permissions.

**Port already in use**
If port 8000 or 3000 is taken, stop the conflicting process or change the port in the `Makefile`.

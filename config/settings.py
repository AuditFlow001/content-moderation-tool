import os
from dotenv import load_dotenv

load_dotenv()

AWS_REGION           = os.getenv("AWS_REGION", "us-east-1")
RAW_MEDIA_BUCKET     = os.getenv("RAW_MEDIA_BUCKET", "auditflow-raw-media")
PROCESSED_BUCKET     = os.getenv("PROCESSED_BUCKET", "auditflow-processed")
DATABASE_URL         = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/auditflow")
OPENAI_API_KEY       = os.getenv("OPENAI_API_KEY", "")
AGENT_HOST           = os.getenv("AGENT_HOST", "http://localhost:8000")
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.75"))

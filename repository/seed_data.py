# Seed script — generates mock content_events and user_risk_scores for dev/testing.

import random
from datetime import datetime, timezone, timedelta

from repository.content_events import insert_content_events_batch
from repository.user_risk_scores import upsert_user_risk_scores_batch

VERDICTS    = ["SAFE", "FLAGGED", "REVIEW"]
CATEGORIES  = ["violence", "nudity", "hate_speech", "drugs", "other", "none"]
SOURCES     = ["rekognition", "gpt4o", "system"]
ACTIONS     = {"SAFE": "none", "FLAGGED": "remove", "REVIEW": "review"}
USERS       = [f"user_{chr(65+i)}" for i in range(10)]  # user_A to user_J


def random_timestamp(days_back: int = 30) -> str:
    delta = timedelta(
        days=random.randint(0, days_back),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59)
    )
    return (datetime.now(timezone.utc) - delta).isoformat()


def seed(n: int = 500):
    print(f"[AuditFlow Seed] Generating {n} mock content_events...")

    records = []
    for i in range(n):
        verdict  = random.choices(VERDICTS, weights=[60, 30, 10])[0]
        category = "none" if verdict == "SAFE" else random.choice(CATEGORIES[:-1])

        records.append({
            "content_id":  f"seed_{i:05d}",
            "s3_key":      f"uploads/seed_{i:05d}.{'mp4' if i % 3 == 0 else 'jpg'}",
            "verdict":     verdict,
            "category":    category,
            "confidence":  round(random.uniform(0.75, 0.99), 4),
            "reasoning":   f"Seeded record {i}",
            "action":      ACTIONS[verdict],
            "source":      random.choice(SOURCES),
            "uploader_id": random.choice(USERS),
            "file_type":   "mp4" if i % 3 == 0 else "jpg",
            "file_size":   random.randint(1024, 10485760),
            "uploaded_at": random_timestamp(30),
        })

    insert_content_events_batch(records)
    print(f"[AuditFlow Seed] {n} records seeded")

    print("[AuditFlow Seed] Seeding user_risk_scores...")
    risk_rows = [
        {
            "uploader_id":          u,
            "total_flags":          random.randint(0, 15),
            "flags_last_7d":        random.randint(0, 5),
            "last_flag_at":         datetime.now(timezone.utc),
            "most_common_category": random.choice(CATEGORIES[:-1]),
            "risk_band":            random.choice(["LOW", "MEDIUM", "HIGH"]),
            "run_date":             datetime.now(timezone.utc).date(),
        }
        for u in USERS
    ]
    upsert_user_risk_scores_batch(risk_rows)
    print("[AuditFlow Seed] user_risk_scores seeded")


if __name__ == "__main__":
    seed(500)

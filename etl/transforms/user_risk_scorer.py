# rolling FLAGGED count → LOW / MEDIUM / HIGH band
# etl/transforms/user_risk_scoring.py

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.window import Window


# ── Risk band thresholds ──────────────────────────────────────────────────────
# These define how many FLAGGED verdicts within the
# rolling window push a user into each risk band.

MEDIUM_THRESHOLD = 2   # 2+ flags → MEDIUM
HIGH_THRESHOLD   = 5   # 5+ flags → HIGH


def compute_user_risk_scores(df: DataFrame) -> DataFrame:
    """
    Identifies repeat offenders from content_events.

    Steps:
      1. Filter to FLAGGED verdicts only
      2. Count flags per uploader_id within a 7-day rolling window
      3. Count total flags per uploader_id (all time)
      4. Assign risk band: LOW / MEDIUM / HIGH
      5. Return user_risk_scores DataFrame

    Output schema:
      uploader_id | total_flags | flags_last_7d |
      last_flag_at | most_common_category | risk_band
    """

    # ── Step 1: Parse timestamp ───────────────────────────────────────────────
    df = df.withColumn(
        "uploaded_ts",
        F.to_timestamp("uploaded_at")
    )

    # ── Step 2: Filter to flagged only ────────────────────────────────────────
    flagged_df = df.filter(F.col("verdict") == "FLAGGED")

    # ── Step 3: Total flags per user (all time) ───────────────────────────────
    total_flags = (
        flagged_df
        .groupBy("uploader_id")
        .agg(
            F.count("*").alias("total_flags"),
            F.max("uploaded_ts").alias("last_flag_at")
        )
    )

    # ── Step 4: Flags in last 7 days ──────────────────────────────────────────
    seven_days_ago = F.current_timestamp() - F.expr("INTERVAL 7 DAYS")

    recent_flags = (
        flagged_df
        .filter(F.col("uploaded_ts") >= seven_days_ago)
        .groupBy("uploader_id")
        .agg(
            F.count("*").alias("flags_last_7d")
        )
    )

    # ── Step 5: Most common violation category per user ───────────────────────
    # Window ranked by count desc — pick rank 1 = most common
    category_window = Window.partitionBy("uploader_id").orderBy(
        F.desc("cat_count")
    )

    top_category = (
        flagged_df
        .groupBy("uploader_id", "category")
        .agg(F.count("*").alias("cat_count"))
        .withColumn("rank", F.rank().over(category_window))
        .filter(F.col("rank") == 1)
        .select("uploader_id", F.col("category").alias("most_common_category"))
    )

    # ── Step 6: Join everything together ─────────────────────────────────────
    result = (
        total_flags
        .join(recent_flags,  on="uploader_id", how="left")
        .join(top_category,  on="uploader_id", how="left")
        .fillna(0, subset=["flags_last_7d"])   # users with no recent flags → 0
    )

    # ── Step 7: Assign risk band ──────────────────────────────────────────────
    result = result.withColumn(
        "risk_band",
        F.when(F.col("total_flags") >= HIGH_THRESHOLD,   "HIGH")
         .when(F.col("total_flags") >= MEDIUM_THRESHOLD, "MEDIUM")
         .otherwise("LOW")
    )

    # ── Step 8: Final column order ────────────────────────────────────────────
    result = result.select(
        "uploader_id",
        "total_flags",
        "flags_last_7d",
        "last_flag_at",
        "most_common_category",
        "risk_band"
    ).orderBy("total_flags", ascending=False)

    return result


def get_high_risk_users(df: DataFrame) -> DataFrame:
    """
    Convenience filter — returns only HIGH risk users.
    Used by the dashboard and PDF report generator.
    """
    scores = compute_user_risk_scores(df)
    return scores.filter(F.col("risk_band") == "HIGH")
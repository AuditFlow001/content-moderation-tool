# flag count + rate by category + time window
# etl/transforms/flag_rate_aggregator.py

from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def compute_flag_rates(df: DataFrame) -> dict:
    """
    Takes the raw content_events DataFrame and computes:
      1. flag_counts_by_category  — total flags per category
      2. flag_rate_by_category    — what % of content in each category is flagged
      3. hourly_flag_counts       — flag volume per hour
      4. daily_flag_counts        — flag volume per day

    Returns a dict of DataFrames, each ready for warehouse write.
    """

    # ── Ensure timestamp column exists ───────────────────────────────────────
    df = df.withColumn(
        "uploaded_ts",
        F.to_timestamp("uploaded_at")          # parse ISO string → timestamp
    )

    results = {}

    # ── 1. Flag counts by category ────────────────────────────────────────────
    results["flag_counts_by_category"] = _flag_counts_by_category(df)

    # ── 2. Flag rate by category ──────────────────────────────────────────────
    results["flag_rate_by_category"] = _flag_rate_by_category(df)

    # ── 3. Hourly flag counts ─────────────────────────────────────────────────
    results["hourly_flag_counts"] = _flag_counts_by_window(df, "hour")

    # ── 4. Daily flag counts ──────────────────────────────────────────────────
    results["daily_flag_counts"] = _flag_counts_by_window(df, "day")

    return results


# ── private transforms ────────────────────────────────────────────────────────

def _flag_counts_by_category(df: DataFrame) -> DataFrame:
    """
    Total FLAGGED content grouped by category.

    Output schema:
      category | flagged_count | reviewed_count | safe_count | total_count
    """
    return (
        df.groupBy("category")
        .agg(
            F.count(
                F.when(F.col("verdict") == "FLAGGED", 1)
            ).alias("flagged_count"),

            F.count(
                F.when(F.col("verdict") == "REVIEW", 1)
            ).alias("reviewed_count"),

            F.count(
                F.when(F.col("verdict") == "SAFE", 1)
            ).alias("safe_count"),

            F.count("*").alias("total_count")
        )
        .orderBy("flagged_count", ascending=False)
    )


def _flag_rate_by_category(df: DataFrame) -> DataFrame:
    """
    What percentage of content in each category gets flagged.

    Output schema:
      category | total_count | flagged_count | flag_rate_pct
    """
    return (
        df.groupBy("category")
        .agg(
            F.count("*").alias("total_count"),
            F.count(
                F.when(F.col("verdict") == "FLAGGED", 1)
            ).alias("flagged_count")
        )
        .withColumn(
            "flag_rate_pct",
            F.round(
                (F.col("flagged_count") / F.col("total_count")) * 100,
                2
            )
        )
        .orderBy("flag_rate_pct", ascending=False)
    )


def _flag_counts_by_window(df: DataFrame, window: str) -> DataFrame:
    """
    Flag counts grouped by time window (hour or day).

    Output schema:
      time_window | verdict | count
    """
    if window == "hour":
        time_col = F.date_trunc("hour", F.col("uploaded_ts"))
    else:
        time_col = F.date_trunc("day",  F.col("uploaded_ts"))

    return (
        df.withColumn("time_window", time_col)
        .groupBy("time_window", "verdict")
        .agg(F.count("*").alias("count"))
        .orderBy("time_window", "verdict")
    )
# etl/spark_job.py

import os
# Add this import at the top of spark_job.py
from etl.transforms.flag_rate_aggregator import compute_flag_rates
from etl.transforms.user_risk_scorer import compute_user_risk_scores
from etl.transforms.db_writer import write_all
from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F

# ── Database config ───────────────────────────────────────────────────────────
DB_URL  = os.environ.get("DATABASE_URL", "jdbc:postgresql://localhost:5432/auditflow")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASS", "postgres")

DB_PROPERTIES = {
    "user":   DB_USER,
    "password": DB_PASS,
    "driver": "org.postgresql.Driver"
}


def get_spark_session() -> SparkSession:
    """
    Initialises and returns the AuditFlow SparkSession.
    Configured with PostgreSQL JDBC driver for warehouse reads/writes.
    """
    spark = (
        SparkSession.builder
        .appName("AuditFlow-ETL")
        .config("spark.sql.shuffle.partitions", "4")      # low — dev/staging
        .config("spark.ui.enabled", "false")              # disable web UI
        .config(
            "spark.jars.packages",
            "org.postgresql:postgresql:42.6.0"            # JDBC driver
        )
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("WARN")    # suppress INFO spam
    return spark


def read_content_events(spark: SparkSession) -> DataFrame:
    """
    Reads the content_events table from PostgreSQL.
    This is the raw verdict output written by Person 1's agent.
    """
    print("[AuditFlow ETL] Reading content_events from warehouse...")

    df = (
        spark.read
        .format("jdbc")
        .option("url", DB_URL)
        .option("dbtable", "content_events")
        .option("user", DB_USER)
        .option("password", DB_PASS)
        .option("driver", "org.postgresql.Driver")
        .load()
    )

    print(f"[AuditFlow ETL] Loaded {df.count()} records from content_events")
    return df


def run_etl():
    print("\n[AuditFlow ETL] ── Starting ETL run ──")

    spark = get_spark_session()

    # Read raw verdicts
    df = read_content_events(spark)

    flag_results = compute_flag_rates(df)

    # Preview each output
    print("\n[AuditFlow ETL] Flag counts by category:")
    flag_results["flag_counts_by_category"].show(truncate=False)

    print("[AuditFlow ETL] Flag rate by category:")
    flag_results["flag_rate_by_category"].show(truncate=False)

    print("[AuditFlow ETL] Hourly flag counts:")
    flag_results["hourly_flag_counts"].show(truncate=False)

    print("[AuditFlow ETL] Daily flag counts:")
    flag_results["daily_flag_counts"].show(truncate=False)

    # User risk scoring
    print("[AuditFlow ETL] Computing user risk scores...")
    risk_df = compute_user_risk_scores(df)

    print("[AuditFlow ETL] User risk scores:")
    risk_df.show(truncate=False)

    paths = write_all(flag_results, risk_df)

    print("[AuditFlow ETL] Output paths:")
    for name, path in paths.items():
        print(f"  {name:<30} → {path}")

    print("[AuditFlow ETL] ── ETL run complete ──\n")
    spark.stop()


if __name__ == "__main__":
    run_etl()
# upsert DataFrames into PostgreSQL via JDBC
# etl/transforms/db_writer.py

import os
from pyspark.sql import DataFrame
from pyspark.sql import functions as F

# ── Config ────────────────────────────────────────────────────────────────────
DB_URL  = os.environ.get("DATABASE_URL", "jdbc:postgresql://localhost:5432/auditflow")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASS", "postgres")

DB_PROPERTIES = {
    "user":     DB_USER,
    "password": DB_PASS,
    "driver":   "org.postgresql.Driver"
}

# Local Parquet output path
PARQUET_BASE_PATH = os.environ.get("PARQUET_OUTPUT_PATH", "etl/output/parquet")


def write_parquet(df: DataFrame, table_name: str, partition_cols: list) -> str:
    """
    Writes a DataFrame to partitioned Parquet files locally.
    Partitioned by date + category for fast dashboard queries.

    Returns the output path.
    """
    output_path = f"{PARQUET_BASE_PATH}/{table_name}"

    (
        df.write
        .mode("overwrite")
        .partitionBy(*partition_cols)
        .parquet(output_path)
    )

    print(f"[AuditFlow ETL] Parquet written → {output_path}")
    print(f"[AuditFlow ETL] Partitioned by: {partition_cols}")
    return output_path


def write_postgres(df: DataFrame, table_name: str, mode: str = "overwrite") -> None:
    """
    Writes a DataFrame to PostgreSQL via JDBC.
    Mode overwrite replaces the table each ETL run (full refresh).
    """
    (
        df.write
        .jdbc(
            url=DB_URL,
            table=table_name,
            mode=mode,
            properties=DB_PROPERTIES
        )
    )
    print(f"[AuditFlow ETL] PostgreSQL write → {table_name} (mode={mode})")


def write_flag_rates(df: DataFrame) -> str:
    """
    Writes flag_rate_by_category DataFrame.
    Partitioned by: date (derived from run time)

    Adds a run_date column so each ETL run is traceable.
    """
    df_with_date = df.withColumn(
        "run_date",
        F.current_date()
    )

    return write_parquet(
        df=df_with_date,
        table_name="flag_rate_by_category",
        partition_cols=["run_date"]
    )


def write_flag_counts_by_category(df: DataFrame) -> str:
    """
    Writes flag_counts_by_category DataFrame.
    Partitioned by: run_date
    """
    df_with_date = df.withColumn("run_date", F.current_date())

    return write_parquet(
        df=df_with_date,
        table_name="flag_counts_by_category",
        partition_cols=["run_date"]
    )


def write_hourly_flags(df: DataFrame) -> str:
    """
    Writes hourly_flag_counts DataFrame.
    Partitioned by: date extracted from time_window
    """
    df_with_date = df.withColumn(
        "partition_date",
        F.to_date(F.col("time_window"))
    )

    return write_parquet(
        df=df_with_date,
        table_name="hourly_flag_counts",
        partition_cols=["partition_date"]
    )


def write_daily_flags(df: DataFrame) -> str:
    """
    Writes daily_flag_counts DataFrame.
    Partitioned by: verdict
    """
    return write_parquet(
        df=df,
        table_name="daily_flag_counts",
        partition_cols=["verdict"]
    )


def write_user_risk_scores(df: DataFrame) -> str:
    """
    Writes user_risk_scores DataFrame.
    Partitioned by: risk_band (LOW / MEDIUM / HIGH)
    So dashboard can instantly query HIGH risk users.
    """
    df_with_date = df.withColumn("run_date", F.current_date())

    return write_parquet(
        df=df_with_date,
        table_name="user_risk_scores",
        partition_cols=["risk_band"]
    )


def write_all(flag_results: dict, risk_df: DataFrame) -> dict:
    """
    Master write function — called from spark_job.py run_etl().
    Writes all aggregated DataFrames to Parquet.

    Args:
        flag_results: dict returned by compute_flag_rates() (AUD-14)
        risk_df:      DataFrame returned by compute_user_risk_scores() (AUD-15)

    Returns:
        dict of output paths for logging
    """
    print("\n[AuditFlow ETL] ── Writing all outputs ──")

    paths = {}

    paths["flag_counts_by_category"] = write_flag_counts_by_category(
        flag_results["flag_counts_by_category"]
    )

    paths["flag_rate_by_category"] = write_flag_rates(
        flag_results["flag_rate_by_category"]
    )

    paths["hourly_flag_counts"] = write_hourly_flags(
        flag_results["hourly_flag_counts"]
    )

    paths["daily_flag_counts"] = write_daily_flags(
        flag_results["daily_flag_counts"]
    )

    paths["user_risk_scores"] = write_user_risk_scores(risk_df)

    print("[AuditFlow ETL] ── All writes complete ──\n")
    return paths
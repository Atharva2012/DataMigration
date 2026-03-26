"""
lakehouse/env_setup.py
----------------------
Step 2 — Lakehouse environment setup.

Creates:
  - The target schema (database) in the configured catalog
  - Bronze Delta tables  (raw landing zone)
  - Silver Delta tables  (cleaned / deduplicated)
  - Gold Delta tables    (business aggregations)
  - Ops tables           (pipeline_runs, dq_results, recon_results)

All tables are created with IF NOT EXISTS — safe to re-run.

Usage (Databricks notebook / REPL):
    from lakehouse.config import load_config
    from lakehouse.env_setup import setup_environment
    cfg = load_config()
    setup_environment(spark, cfg)
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from lakehouse.config import Config

if TYPE_CHECKING:
    from pyspark.sql import SparkSession

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# DDL templates
# ---------------------------------------------------------------------------

# Each entry: (table_attr_on_cfg, layer, ddl_body_without_create_header)
# We build the full CREATE TABLE statement in _create_table().

_BRONZE_ORDERS_DDL = """
    order_id     BIGINT        NOT NULL,
    customer_id  BIGINT        NOT NULL,
    product_id   BIGINT        NOT NULL,
    date_id      INT           NOT NULL,
    qty          INT           NOT NULL,
    amount       DECIMAL(12,2) NOT NULL,
    status       STRING        NOT NULL,
    updated_at   TIMESTAMP     NOT NULL,
    -- Bronze metadata columns
    _ingestion_ts  TIMESTAMP   NOT NULL,
    _batch_id      INT         NOT NULL,
    _source_file   STRING      NOT NULL
"""

_BRONZE_CUSTOMERS_DDL = """
    customer_id  BIGINT    NOT NULL,
    region       STRING    NOT NULL,
    signup_date  DATE      NOT NULL,
    updated_at   TIMESTAMP NOT NULL,
    _ingestion_ts TIMESTAMP NOT NULL,
    _batch_id     INT       NOT NULL,
    _source_file  STRING    NOT NULL
"""

_BRONZE_PRODUCTS_DDL = """
    product_id  BIGINT        NOT NULL,
    category    STRING        NOT NULL,
    price       DECIMAL(10,2) NOT NULL,
    updated_at  TIMESTAMP     NOT NULL,
    _ingestion_ts TIMESTAMP   NOT NULL,
    _batch_id     INT         NOT NULL,
    _source_file  STRING      NOT NULL
"""

_BRONZE_DATE_DDL = """
    date_id     INT    NOT NULL,
    date        DATE   NOT NULL,
    year        INT    NOT NULL,
    month       INT    NOT NULL,
    day         INT    NOT NULL,
    weekofyear  INT    NOT NULL,
    _ingestion_ts TIMESTAMP NOT NULL,
    _batch_id     INT       NOT NULL,
    _source_file  STRING    NOT NULL
"""

_SILVER_ORDERS_DDL = """
    order_id     BIGINT        NOT NULL,
    customer_id  BIGINT        NOT NULL,
    product_id   BIGINT        NOT NULL,
    date_id      INT           NOT NULL,
    qty          INT           NOT NULL,
    amount       DECIMAL(12,2) NOT NULL,
    status       STRING        NOT NULL,
    updated_at   TIMESTAMP     NOT NULL,
    _silver_ts   TIMESTAMP     NOT NULL
"""

_SILVER_CUSTOMERS_DDL = """
    customer_id  BIGINT    NOT NULL,
    region       STRING    NOT NULL,
    signup_date  DATE      NOT NULL,
    updated_at   TIMESTAMP NOT NULL,
    _silver_ts   TIMESTAMP NOT NULL
"""

_SILVER_PRODUCTS_DDL = """
    product_id  BIGINT        NOT NULL,
    category    STRING        NOT NULL,
    price       DECIMAL(10,2) NOT NULL,
    updated_at  TIMESTAMP     NOT NULL,
    _silver_ts  TIMESTAMP     NOT NULL
"""

_GOLD_DAILY_REVENUE_DDL = """
    date_id          INT           NOT NULL,
    region           STRING        NOT NULL,
    total_revenue    DECIMAL(18,2) NOT NULL,
    total_orders     BIGINT        NOT NULL,
    avg_order_value  DECIMAL(12,2) NOT NULL,
    _gold_ts         TIMESTAMP     NOT NULL
"""

_GOLD_TOP_PRODUCTS_DDL = """
    product_id    BIGINT        NOT NULL,
    category      STRING        NOT NULL,
    total_revenue DECIMAL(18,2) NOT NULL,
    total_qty     BIGINT        NOT NULL,
    order_count   BIGINT        NOT NULL,
    _gold_ts      TIMESTAMP     NOT NULL
"""

_GOLD_CUSTOMER_LTV_DDL = """
    customer_id   BIGINT        NOT NULL,
    region        STRING        NOT NULL,
    total_spent   DECIMAL(18,2) NOT NULL,
    order_count   BIGINT        NOT NULL,
    avg_order_val DECIMAL(12,2) NOT NULL,
    first_order_date DATE,
    last_order_date  DATE,
    _gold_ts      TIMESTAMP     NOT NULL
"""

_OPS_PIPELINE_RUNS_DDL = """
    run_id       STRING    NOT NULL,
    stage        STRING    NOT NULL,
    batch_id     INT,
    status       STRING    NOT NULL,
    started_at   TIMESTAMP NOT NULL,
    finished_at  TIMESTAMP,
    rows_read    BIGINT,
    rows_written BIGINT,
    error_msg    STRING
"""

_OPS_DQ_RESULTS_DDL = """
    run_id        STRING    NOT NULL,
    batch_id      INT,
    table_name    STRING    NOT NULL,
    check_name    STRING    NOT NULL,
    status        STRING    NOT NULL,
    metric_value  DOUBLE,
    threshold     DOUBLE,
    checked_at    TIMESTAMP NOT NULL,
    details       STRING
"""

_OPS_RECON_RESULTS_DDL = """
    run_id           STRING    NOT NULL,
    batch_id         INT,
    entity           STRING    NOT NULL,
    source_count     BIGINT,
    target_count     BIGINT,
    source_revenue   DECIMAL(18,2),
    target_revenue   DECIMAL(18,2),
    row_diff         BIGINT,
    revenue_diff     DECIMAL(18,2),
    status           STRING    NOT NULL,
    reconciled_at    TIMESTAMP NOT NULL,
    details          STRING
"""


# ---------------------------------------------------------------------------
# Table registry
# (table_attr, layer, partition_cols, ddl_body)
# ---------------------------------------------------------------------------

TABLE_REGISTRY: list[tuple[str, str, list[str], str]] = [
    # Bronze
    ("bronze_orders",    "bronze", ["_batch_id"],  _BRONZE_ORDERS_DDL),
    ("bronze_customers", "bronze", ["_batch_id"],  _BRONZE_CUSTOMERS_DDL),
    ("bronze_products",  "bronze", ["_batch_id"],  _BRONZE_PRODUCTS_DDL),
    ("bronze_date",      "bronze", [],              _BRONZE_DATE_DDL),
    # Silver
    ("silver_orders",    "silver", [],              _SILVER_ORDERS_DDL),
    ("silver_customers", "silver", [],              _SILVER_CUSTOMERS_DDL),
    ("silver_products",  "silver", [],              _SILVER_PRODUCTS_DDL),
    # Gold
    ("gold_daily_revenue", "gold", [],              _GOLD_DAILY_REVENUE_DDL),
    ("gold_top_products",  "gold", [],              _GOLD_TOP_PRODUCTS_DDL),
    ("gold_customer_ltv",  "gold", [],              _GOLD_CUSTOMER_LTV_DDL),
    # Ops
    ("ops_pipeline_runs",  "ops",  [],              _OPS_PIPELINE_RUNS_DDL),
    ("ops_dq_results",     "ops",  [],              _OPS_DQ_RESULTS_DDL),
    ("ops_recon_results",  "ops",  [],              _OPS_RECON_RESULTS_DDL),
]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _create_schema(spark: "SparkSession", cfg: Config) -> None:
    """Create the target schema if it does not exist."""
    fq_schema = f"{cfg.catalog}.{cfg.schema}"
    logger.info("Creating schema if not exists: %s", fq_schema)
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {fq_schema}")
    logger.info("Schema ready: %s", fq_schema)


def _create_table(
    spark: "SparkSession",
    cfg: Config,
    table_attr: str,
    layer: str,
    partition_cols: list[str],
    ddl_body: str,
) -> None:
    """Create a single Delta table using LOCATION for external tables."""
    full_name = cfg.full_table(table_attr)
    location = cfg.table_path(layer, table_attr)

    partition_clause = ""
    if partition_cols:
        cols = ", ".join(partition_cols)
        partition_clause = f"PARTITIONED BY ({cols})"

    ddl = f"""
        CREATE TABLE IF NOT EXISTS {full_name} (
            {ddl_body.strip()}
        )
        USING DELTA
        {partition_clause}
        LOCATION '{location}'
    """

    logger.info("Creating table if not exists: %s  →  %s", full_name, location)
    spark.sql(ddl)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def setup_environment(spark: "SparkSession", cfg: Config) -> None:
    """
    Run the full Step 2 environment setup.

    Parameters
    ----------
    spark : SparkSession
        Active Spark session (provided automatically in Databricks).
    cfg : Config
        Loaded config object from lakehouse.config.load_config().
    """
    logger.info("=== Step 2: Lakehouse Environment Setup ===")

    # 1. Schema
    _create_schema(spark, cfg)

    # 2. All tables
    for table_attr, layer, partition_cols, ddl_body in TABLE_REGISTRY:
        _create_table(spark, cfg, table_attr, layer, partition_cols, ddl_body)

    logger.info("=== Environment setup complete. %d tables registered. ===", len(TABLE_REGISTRY))

    # 3. Print summary for notebook output
    _print_summary(spark, cfg)


def _print_summary(spark: "SparkSession", cfg: Config) -> None:
    """Display all created tables via SHOW TABLES."""
    fq_schema = f"{cfg.catalog}.{cfg.schema}"
    print(f"\n{'='*60}")
    print(f"  Lakehouse schema: {fq_schema}")
    print(f"  Base path:        {cfg.base_path}")
    print(f"{'='*60}")
    rows = spark.sql(f"SHOW TABLES IN {fq_schema}").collect()
    print(f"  Tables ({len(rows)}):")
    for row in rows:
        print(f"    • {row['tableName']}")
    print(f"{'='*60}\n")

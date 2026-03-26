"""
tests/test_env_setup.py
-----------------------
Unit tests for Step 2 (config loading + DDL registry).
These run locally with pytest — no Spark required for config tests.
"""

import os
import textwrap
import tempfile
from pathlib import Path

import pytest

from lakehouse.config import load_config, Config
from lakehouse.env_setup import TABLE_REGISTRY


# ---------------------------------------------------------------------------
# Config tests
# ---------------------------------------------------------------------------

MINIMAL_CONFIG = textwrap.dedent("""\
    catalog: "test_catalog"
    schema: "test_schema"
    base_path: "dbfs:/test/lakehouse"
    exports_path: "dbfs:/test/exports"
    layers:
      bronze: "bronze"
      silver: "silver"
      gold: "gold"
      ops: "ops"
    tables:
      bronze_orders: "bronze_orders"
      bronze_customers: "bronze_customers"
      bronze_products: "bronze_products"
      bronze_date: "bronze_date"
      silver_orders: "silver_orders"
      silver_customers: "silver_customers"
      silver_products: "silver_products"
      gold_daily_revenue: "gold_daily_revenue"
      gold_top_products: "gold_top_products"
      gold_customer_ltv: "gold_customer_ltv"
      ops_pipeline_runs: "ops_pipeline_runs"
      ops_dq_results: "ops_dq_results"
      ops_recon_results: "ops_recon_results"
    pipeline:
      batch_id_start: 0
      batch_id_end: 2
      dq_null_threshold: 0.01
""")


@pytest.fixture
def cfg(tmp_path) -> Config:
    env_file = tmp_path / "env.yaml"
    env_file.write_text(MINIMAL_CONFIG)
    return load_config(env_file)


def test_config_loads_catalog(cfg):
    assert cfg.catalog == "test_catalog"


def test_config_loads_schema(cfg):
    assert cfg.schema == "test_schema"


def test_config_full_table(cfg):
    result = cfg.full_table("bronze_orders")
    assert result == "test_catalog.test_schema.bronze_orders"


def test_config_table_path(cfg):
    result = cfg.table_path("bronze", "bronze_orders")
    assert result == "dbfs:/test/lakehouse/bronze/bronze_orders"


def test_config_table_path_gold(cfg):
    result = cfg.table_path("gold", "gold_daily_revenue")
    assert result == "dbfs:/test/lakehouse/gold/gold_daily_revenue"


def test_pipeline_settings(cfg):
    assert cfg.pipeline.batch_id_start == 0
    assert cfg.pipeline.batch_id_end == 2
    assert cfg.pipeline.dq_null_threshold == pytest.approx(0.01)


def test_config_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_config("/nonexistent/path/env.yaml")


# ---------------------------------------------------------------------------
# Table registry tests
# ---------------------------------------------------------------------------

def test_registry_has_correct_count():
    # 4 bronze + 3 silver + 3 gold + 3 ops
    assert len(TABLE_REGISTRY) == 13


def test_registry_all_have_four_fields():
    for entry in TABLE_REGISTRY:
        assert len(entry) == 4, f"Registry entry malformed: {entry}"


def test_registry_layers_are_valid():
    valid_layers = {"bronze", "silver", "gold", "ops"}
    for table_attr, layer, _, _ in TABLE_REGISTRY:
        assert layer in valid_layers, f"{table_attr} has invalid layer: {layer}"


def test_registry_bronze_tables_have_partition():
    """Bronze tables (except date) should be partitioned by _batch_id."""
    bronze_entries = [(attr, part) for attr, layer, part, _ in TABLE_REGISTRY if layer == "bronze"]
    for attr, partition_cols in bronze_entries:
        if attr == "bronze_date":
            continue  # date dim is small — no partition needed
        assert "_batch_id" in partition_cols, f"{attr} missing _batch_id partition"


def test_registry_ddl_bodies_not_empty():
    for table_attr, _, _, ddl_body in TABLE_REGISTRY:
        assert ddl_body.strip(), f"{table_attr} has empty DDL body"


def test_ops_tables_present():
    ops_tables = {attr for attr, layer, _, _ in TABLE_REGISTRY if layer == "ops"}
    assert "ops_pipeline_runs" in ops_tables
    assert "ops_dq_results" in ops_tables
    assert "ops_recon_results" in ops_tables

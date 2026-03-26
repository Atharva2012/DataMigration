"""
lakehouse/config.py
-------------------
Loads env.yaml and provides a single Config object used by every pipeline stage.
On Databricks, pass config_path explicitly or set LAKEHOUSE_CONFIG env var.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _find_config() -> Path:
    """Search for env.yaml in: env var → configs/ next to this file → cwd."""
    env_override = os.environ.get("LAKEHOUSE_CONFIG")
    if env_override:
        return Path(env_override)

    candidates = [
        Path(__file__).parent.parent / "configs" / "env.yaml",
        Path.cwd() / "configs" / "env.yaml",
        Path.cwd() / "env.yaml",
    ]
    for p in candidates:
        if p.exists():
            return p

    raise FileNotFoundError(
        "Could not find env.yaml. "
        "Copy configs/env.example.yaml → configs/env.yaml and fill in your values, "
        "or set the LAKEHOUSE_CONFIG environment variable to the full path."
    )


# ---------------------------------------------------------------------------
# Config dataclass
# ---------------------------------------------------------------------------

@dataclass
class LayerPaths:
    bronze: str
    silver: str
    gold: str
    ops: str


@dataclass
class TableNames:
    # Bronze
    bronze_orders: str
    bronze_customers: str
    bronze_products: str
    bronze_date: str
    # Silver
    silver_orders: str
    silver_customers: str
    silver_products: str
    # Gold
    gold_daily_revenue: str
    gold_top_products: str
    gold_customer_ltv: str
    # Ops
    ops_pipeline_runs: str
    ops_dq_results: str
    ops_recon_results: str


@dataclass
class PipelineSettings:
    batch_id_start: int = 0
    batch_id_end: int = 2
    dq_null_threshold: float = 0.01


@dataclass
class Config:
    catalog: str
    schema: str
    base_path: str
    exports_path: str
    layers: LayerPaths
    tables: TableNames
    pipeline: PipelineSettings

    # ------------------------------------------------------------------
    # Convenience: fully-qualified table identifier for SQL / DeltaTable
    # ------------------------------------------------------------------

    def full_table(self, table_attr: str) -> str:
        """Return catalog.schema.table_name for Unity Catalog."""
        table_name = getattr(self.tables, table_attr)
        return f"{self.catalog}.{self.schema}.{table_name}"

    def table_path(self, layer: str, table_attr: str) -> str:
        """Return the Delta table storage path for a given layer + table."""
        layer_subpath = getattr(self.layers, layer)
        table_name = getattr(self.tables, table_attr)
        return f"{self.base_path}/{layer_subpath}/{table_name}"


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

def load_config(config_path: str | Path | None = None) -> Config:
    """
    Load and validate env.yaml.

    Parameters
    ----------
    config_path:
        Explicit path to env.yaml. If None, auto-discovers via _find_config().

    Returns
    -------
    Config
        Fully populated Config dataclass.
    """
    path = Path(config_path) if config_path else _find_config()

    with open(path, "r") as f:
        raw: dict[str, Any] = yaml.safe_load(f)

    layers_raw = raw.get("layers", {})
    tables_raw = raw.get("tables", {})
    pipeline_raw = raw.get("pipeline", {})

    return Config(
        catalog=raw["catalog"],
        schema=raw["schema"],
        base_path=raw["base_path"],
        exports_path=raw["exports_path"],
        layers=LayerPaths(
            bronze=layers_raw.get("bronze", "bronze"),
            silver=layers_raw.get("silver", "silver"),
            gold=layers_raw.get("gold", "gold"),
            ops=layers_raw.get("ops", "ops"),
        ),
        tables=TableNames(
            bronze_orders=tables_raw.get("bronze_orders", "bronze_orders"),
            bronze_customers=tables_raw.get("bronze_customers", "bronze_customers"),
            bronze_products=tables_raw.get("bronze_products", "bronze_products"),
            bronze_date=tables_raw.get("bronze_date", "bronze_date"),
            silver_orders=tables_raw.get("silver_orders", "silver_orders"),
            silver_customers=tables_raw.get("silver_customers", "silver_customers"),
            silver_products=tables_raw.get("silver_products", "silver_products"),
            gold_daily_revenue=tables_raw.get("gold_daily_revenue", "gold_daily_revenue"),
            gold_top_products=tables_raw.get("gold_top_products", "gold_top_products"),
            gold_customer_ltv=tables_raw.get("gold_customer_ltv", "gold_customer_ltv"),
            ops_pipeline_runs=tables_raw.get("ops_pipeline_runs", "ops_pipeline_runs"),
            ops_dq_results=tables_raw.get("ops_dq_results", "ops_dq_results"),
            ops_recon_results=tables_raw.get("ops_recon_results", "ops_recon_results"),
        ),
        pipeline=PipelineSettings(
            batch_id_start=pipeline_raw.get("batch_id_start", 0),
            batch_id_end=pipeline_raw.get("batch_id_end", 2),
            dq_null_threshold=pipeline_raw.get("dq_null_threshold", 0.01),
        ),
    )

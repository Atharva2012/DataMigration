# Databricks notebook source
# Step 2 — Lakehouse Environment Setup
# =====================================
# Run this notebook once (or re-run safely — all DDL uses IF NOT EXISTS).
# Prereqs:
#   1. This repo is attached via Databricks Repos.
#   2. configs/env.yaml exists and is filled in (see env.example.yaml).
#   3. The package is installed:  %pip install -e /Workspace/Repos/<you>/lakehouse_project

# COMMAND ----------

# MAGIC %pip install -e /Workspace/Repos/<your-username>/lakehouse_project

# COMMAND ----------

import logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")

# COMMAND ----------

from lakehouse.config import load_config

# Point to your env.yaml — adjust path if needed.
# If LAKEHOUSE_CONFIG env var is set, you can call load_config() with no args.
cfg = load_config("/Workspace/Repos/<your-username>/lakehouse_project/configs/env.yaml")

print("Config loaded:")
print(f"  Catalog  : {cfg.catalog}")
print(f"  Schema   : {cfg.schema}")
print(f"  Base path: {cfg.base_path}")

# COMMAND ----------

from lakehouse.env_setup import setup_environment

setup_environment(spark, cfg)

# COMMAND ----------

# Verify — describe one table to confirm Delta metadata is correct
spark.sql(f"DESCRIBE EXTENDED {cfg.full_table('bronze_orders')}").show(50, truncate=False)

# COMMAND ----------

# Quick check: list all tables in the schema
spark.sql(f"SHOW TABLES IN {cfg.catalog}.{cfg.schema}").show(truncate=False)

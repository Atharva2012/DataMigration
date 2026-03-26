# Lakehouse Migration Project

End-to-end migration from a legacy warehouse CSV export to a **Databricks Delta Lake** lakehouse, covering Bronze → Silver → Gold layers with data quality checks, reconciliation, and orchestration.

---

## Project Structure

```
lakehouse_project/
├── lakehouse/                  # Core Python package
│   ├── bronze/                 # Raw ingestion logic
│   ├── silver/                 # Cleansing & deduplication
│   ├── gold/                   # Business-ready aggregations
│   └── ops/                    # DQ checks, recon, pipeline logging
├── notebooks/                  # Databricks notebooks (one per step)
├── configs/                    # Environment & table configs (YAML)
├── scripts/                    # Local dev / CI helper scripts
├── tests/                      # Unit tests (pytest)
├── requirements.txt
├── setup.py
└── .github/
    └── workflows/
        └── ci.yml              # GitHub Actions: lint + test on push
```

---

## Pipeline Stages

| Step | Stage         | Description                                      |
|------|---------------|--------------------------------------------------|
| 1    | Data Gen      | Generate legacy warehouse CSV exports            |
| 2    | Env Setup     | Scaffold lakehouse layers & ops tables           |
| 3    | Bronze        | Ingest raw CSVs → Delta with metadata            |
| 4    | Silver        | Deduplicate, type-cast, MERGE into silver tables |
| 5    | Gold          | Aggregate marts (revenue, LTV, top products)     |
| 6    | DQ Checks     | Uniqueness, nulls, referential integrity         |
| 7    | Reconciliation| Source vs lakehouse row/revenue counts           |
| 8    | Orchestration | Databricks Workflows DAG                         |
| 9    | Perf Tuning   | OPTIMIZE, ZORDER, partition benchmarks           |

---

## Quickstart (Databricks)

### 1. Connect Databricks Repos to this GitHub repo
`Workspace → Repos → Add Repo → paste your GitHub URL`

### 2. Install the package in your cluster
```bash
pip install -e /Workspace/Repos/<your-username>/lakehouse_project
```
Or attach `setup.py` via cluster init script.

### 3. Set up config
Copy `configs/env.example.yaml` → `configs/env.yaml` and fill in your catalog/schema/paths.

### 4. Run notebooks in order
```
notebooks/02_env_setup.py
notebooks/03_bronze_ingest.py
...
```

---

## Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run tests
pytest tests/

# Generate sample data (Step 1)
python scripts/generate_data.py
```

---

## Requirements
- Databricks Runtime 13.3 LTS+ (includes Delta Lake 2.4+, PySpark 3.4+)
- Python 3.10+
- Unity Catalog enabled (recommended) or Hive metastore

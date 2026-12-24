# Future Scaling & Enterprise Architecture Notes

Reference notes for evolving the **Energy Market Intelligence Platform** pipeline beyond the current free-tier GitHub Actions + DuckDB setup.

---

## Why Full MaStR Refreshes Take 5–15 Minutes
The official `Gesamtdatenexport_*.zip` from BNetzA (~3 GB compressed, tens of GB uncompressed XML) contains **every electricity unit in Germany** (millions of solar panels and residential home batteries), not just wind. Parsing it from scratch on a single runner is normally a 5–15 minute job.

---

## Current Architecture (Portfolio / Free Tier)
- **Scheduler:** GitHub Actions (`cron: '0 6 1 * *'` + manual `workflow_dispatch`)
- **Pre-check:** Compares latest MaStR release date against `MAX(snapshot_date)` and skips unchanged releases in ~1s
- **Download:** `aria2c -x 8 -s 8` parallel download with `requests` retry/Range-resume fallback
- **Parsing:** Byte-level pre-filtering on `EinheitenStromSpeicher` before XML parsing
- **Storage:** Atomic-staged DuckDB (`db/wind_intelligence.duckdb`) committed to Git and served by Streamlit Cloud

---

## Enterprise Patterns for Future Upgrades

### 1. Incremental / Delta Ingestion (Biggest Speedup)
- Store a `last_updated` watermark (e.g., `2026-12-24`).
- Query only records where `DatumLetzteAktualisierung > last_updated` via MaStR API / SOAP / OData endpoints.
- Upsert changed rows into the warehouse daily (seconds instead of minutes).
- Keep the full bulk ZIP reload for quarterly/annual reconciliation.

### 2. Medallion Architecture (Bronze → Silver → Gold)
Decouple ingestion from dashboards using cloud object storage (**Azure Blob / AWS S3 / GCS / Cloudflare R2**):
- **Bronze (Raw):** Raw MaStR ZIP archived untouched for auditability.
- **Silver (Clean / Parquet):** Convert XML to compressed columnar **Parquet / Delta Lake** tables once.
- **Gold (Business):** Pre-aggregated KPI tables (`snapshots`, `bess_summary`, operator rollups) read instantly by Streamlit / Power BI / Tableau.

### 3. Faster Tools & Parallel Compute
| Tool | Replaces | Benefit |
| :--- | :--- | :--- |
| `aria2c` / `rclone` / `azcopy` | Single-stream Python download | Saturates bandwidth with parallel connections & auto-resume. |
| Rust / Go / `lxml` parser | Pure-Python `ElementTree` | 5–20× faster XML parsing with lower memory. |
| DuckDB / Polars | Pandas for large files | Multi-core vectorized processing on a single node. |
| Apache Spark / Databricks | Single-node scripts | Distributed parallel processing across clusters. |
| dbt | Raw SQL strings in Python | Version-controlled SQL models with built-in data quality tests. |

### 4. Production Storage & Orchestration
- **Move `.duckdb` out of Git history:** Upload the built database/Parquet files to **GitHub Releases** (`latest` tag), **Cloudflare R2**, **AWS S3**, or **Azure Blob Storage** and download on app startup.
- **Orchestrators:**
  - *Small/mid teams:* **Prefect**, **Dagster**, or GitHub Actions with failure alerting (auto-opened GitHub Issue / Slack / email).
  - *Enterprise (e.g., Azure environments):* **Azure Data Factory** or **Databricks Workflows** running containerized **Azure Container Apps Jobs**.

### 5. Easy Next Step (When Ready)
1. Switch `pipeline.yml` cron from monthly (`0 6 1 * *`) to weekly (`0 6 * * 1`) if you want snapshots to stay under 30 days even after a missed run.
2. Separate `tier2` (LLM/RAG extraction) into its own workflow file.
3. Add a failure notification step (e.g., auto-creating a GitHub Issue when `tier1` fails).
4. Remove unused `fsspec[http]` from `requirements.txt` and point local `git remote origin` to `https://github.com/gaurav-619/Market-intelligence-platform.git`.

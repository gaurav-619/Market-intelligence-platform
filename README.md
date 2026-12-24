# Energy Market Intelligence Platform

> **Institutional Market Intelligence Platform for Germany's Onshore Wind Infrastructure, Permitting Pipeline, Corporate Asset Ownership, and Co-Located Battery Energy Storage (BESS).**

🌐 **Live Web Application:** Deployed on [Streamlit Community Cloud](https://share.streamlit.io/) *(update URL here after renaming your Streamlit Cloud app)*

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://share.streamlit.io/)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![DuckDB OLAP](https://img.shields.io/badge/DuckDB-In--Process%20Columnar-FFF000.svg)](https://duckdb.org/)
[![Streamlit UI](https://img.shields.io/badge/Streamlit-1.50%2B-FF4B4B.svg)](https://streamlit.io/)
[![Regulatory Data](https://img.shields.io/badge/Data-BNetzA%20MaStR-008080.svg)](https://www.marktstammdatenregister.de/)
[![Statutory Audit](https://img.shields.io/badge/Statutory-§%2025%20EEG-green.svg)](https://www.gesetze-im-internet.de/eeg_2014/__25.html)

---

## 1. Executive Summary & Core Value Proposition

Evaluating renewable energy investments, M&A portfolios, and repowering pipelines in Germany typically requires weeks of fragmented, manual research. Analysts and asset managers are forced to:
- Download multi-gigabyte raw regulatory dumps from the Federal Network Agency (*Bundesnetzagentur* MaStR).
- Manually decipher tens of thousands of decentralized project special purpose vehicles (*GmbH & Co. KG*) in spreadsheets to identify the true parent utilities.
- Calculate statutory subsidy expiration dates under the Renewable Energy Sources Act (*EEG*) turbine by turbine.
- Cross-reference unstructured corporate disclosures, interim reports, and press releases without audit trails.

**The Energy Market Intelligence Platform replaces this manual, error-prone workflow with an automated, live intelligence suite:**
- **Automated Registry Ingestion:** Ingests and processes 39,433 wind assets (30,681 operating at 73.19 GW; 8,752 planned pipeline units at 54.29 GW) and wind-linked storage records from the live **2026-12-24** BNetzA MaStR release into an in-process 18.26 MB DuckDB warehouse.
- **Deterministic Operator Resolution:** Digitalizes corporate hierarchy mapping by resolving 93.05% of the operating commercial fleet (28,549 / 30,681 turbines) from decentralized project SPVs to consolidated parent utilities (e.g., RWE, EnBW, Alterric, wpd, PROKON).
- **Statutory Subsidy Cliff Screener:** Automatically models statutory remuneration under § 25 EEG, pinpointing Germany's **13.9 GW post-EEG subsidy cliff** (10,956 operating turbines) exposed to unhedged merchant power prices.
- **Hybrid Storage Optimization:** Programmatically screens 662 wind-co-located battery storage (BESS) matches (622 operating at 70.67 MW, 40 planned at 107.74 MW) using strict operator ID and postal code matching (`0` operator-ID mismatches) to identify co-located assets mitigating negative price curtailment (*Abregelung*).
- **Dual-Tier Audit Governance:** Enforces rigorous provenance tracking separating official statutory registry ground truth (Tier 1) from preliminary corporate claims (Tier 2).

---

## 2. Screenshot Walkthrough

### View 1: Executive Overview
*High-level portfolio KPIs, platform health indicators, statutory benchmarks, and module navigation.*
![Executive Overview](docs/screenshots/01_overview.png)

### View 2: Regional Capacity & Density Landscape
*Interactive Germany choropleth map, Bundesland capacity rankings, and 25-year installation timeline slider.*
![Market Landscape](docs/screenshots/02_market_landscape.png)

### View 3: Permitting Radar & Bottleneck Screener
*Dual-lens permitting cycle times (historical snapshot vs. active pipeline) with project-level BImSchG drill-down.*
![Pipeline Radar](docs/screenshots/03_pipeline_radar.png)

### View 4: Corporate Operator Intelligence & Repowering Radar
*Consolidated parent utility market share, 20-year EEG statutory expiration cliff, and repowering candidate screener.*
![Operator Intelligence](docs/screenshots/04_operator_intelligence.png)

### View 5: Storage Co-Location Screener (Wind + BESS)
*Hybrid density scatter plot and asset-level BESS screener with paired MaStR Unit IDs.*
![Storage Co-Location Screener](docs/screenshots/05_storage_colocation.png)

### View 6: Data Trust Center & Provenance
*Real-time platform health audit, bilingual legal citations, and Tier 2 corporate claim verification workflow.*
![Data Trust Center](docs/screenshots/06_data_trust_center.png)

---

## 3. Key Audited Figures & Regulatory Ground Truth (Snapshot: `2026-12-24`)

### A. The 20-Year EEG Subsidy Cliff (§ 25 Abs. 1 Satz 3 EEG)
* **Statutory Calendar-Year Cutoff (Platform Standard):** **13,931.7 MW (13.9 GW) across 10,956 turbines**  
  Under German energy law (§ 25 EEG), statutory feed-in tariffs run for 20 calendar years plus the commissioning year (`YEAR(inbetriebnahmedatum) <= YEAR(CURRENT_DATE) - 20`, i.e. `<= 2006`).
* **Rolling 20-Year Day Cutoff (Secondary Lens):** **13,698.5 MW (13.7 GW) across 10,831 turbines** (`inbetriebnahmedatum <= CURRENT_DATE - INTERVAL 20 YEAR`).
* Both definitions are reconciled in [`docs/EEG_SPLIT_AND_BAYERN_PERMITTING_AUDIT.md`](docs/EEG_SPLIT_AND_BAYERN_PERMITTING_AUDIT.md) (historical baseline snapshot `2026-09-27`).

### B. Dual-Lens Permitting Cycle Times in Bavaria (Bayern)
* **Historical Commissioned Baseline:** **21.0 months** (🟢 Green / Fast) for projects that already reached COD.
* **Active Forward Pipeline:** **30.4 months** median across 474 planned Bavarian units (🔴 Red / Bottleneck, `>27 mo`), reflecting expanded BImSchG environmental reviews and 10H legacy friction.
* The dashboard displays both metrics side-by-side with color-coded contextual badges to prevent misleading due diligence conclusions.

### C. Co-Located Battery Storage (BESS) & BNetzA MaStR Matching
* **Operating Fleet:** **70.7 MW across 622 operating wind-co-located battery units** (mean unit size ~114 kW), plus **107.7 MW across 40 planned units** (662 total strict co-located matches in the `2026-12-24` snapshot).
* **Deterministic Matching Rule:** Strict joint condition `(operator_mastr_id = wind_operator_id AND postleitzahl = wind_plz)`. Residential rooftop batteries are naturally excluded because homeowners own zero wind turbines.
* **Federal Government Verification:** Unit `SEE906749239827` (*Stromspeicher Jesow*, 25 MW, PLZ 19260) matched to wind turbine `SEE905058508594` (*WPK_09*, 3.9 MW), operated by `Windpark Kloddram GmbH` (`ABR927157249000`).
* **Official Registry Proof:** [BNetzA MaStR Record 8624153](https://www.marktstammdatenregister.de/MaStR/Einheit/Detail/IndexOeffentlich/8624153) | [Verification Artifact](docs/screenshots/bnetza_mastr_proof_general.png).

---

## 4. Institutional Documentation Suite

For detailed technical specifications, mathematical formulas, and audit logs, refer to `docs/`:

| Document | Scope & Coverage |
| :--- | :--- |
| **[`docs/MASTER_WALKTHROUGH_AND_KPI_REFERENCE.md`](docs/MASTER_WALKTHROUGH_AND_KPI_REFERENCE.md)** | Mathematical definitions, DDL schemas, exact SQL queries, and visual mappings for every KPI across all 6 views. |
| **[`docs/EEG_SPLIT_AND_BAYERN_PERMITTING_AUDIT.md`](docs/EEG_SPLIT_AND_BAYERN_PERMITTING_AUDIT.md)** | In-depth legal and analytical reconciliation of the 13.1 GW vs. 14.1 GW EEG split and Bayern's 30.5-month permitting duration. |
| **[`docs/CODE_REVISION_LOG.md`](docs/CODE_REVISION_LOG.md)** | File-by-file audit and change history for all code and configuration files. |
| **[`docs/SYSTEM_ARCHITECTURE_AND_DEEP_DIVE.md`](docs/SYSTEM_ARCHITECTURE_AND_DEEP_DIVE.md)** | Deep-dive on DuckDB columnar OLAP engine, MaStR joins, parent rollup heuristics, and multilingual RAG pipelines. |
| **[`docs/PIPELINE_EXECUTION_LOG.md`](docs/PIPELINE_EXECUTION_LOG.md)** | Pipeline run history, SHA-256 integrity hashes, row ingestion rates, and stage runtimes. |
| **[`docs/VERIFICATION_AUDIT_REPORT.md`](docs/VERIFICATION_AUDIT_REPORT.md)** | Automated test results validating database constraints, widget decoupling, and error handling. |
| **[`docs/FUTURE_SCALING_AND_ARCHITECTURE_NOTES.md`](docs/FUTURE_SCALING_AND_ARCHITECTURE_NOTES.md)** | Notes for scaling beyond GitHub Actions + DuckDB (incremental ingestion, Parquet/Medallion, cloud storage, orchestrators). |

---

## 5. Technology Stack

| Layer | Technology | Function |
| :--- | :--- | :--- |
| **Database** | **DuckDB** (`v1.5.2+`) | In-process 18.26 MB columnar database providing fast aggregations over 39,400+ wind and co-located storage records (`2026-12-24` snapshot). |
| **Pipeline Automation** | **GitHub Actions + `aria2c`** | Automated monthly refresh (`cron: '0 6 1 * *'`) with release date pre-check, parallel `aria2c` download with retry/resume fallback, and UTF-16/UTF-8 XML byte-filtering (~10 min full run). |
| **Backend** | **Python** (`3.11+`) | Vectorized processing with Pandas, NumPy, and regulatory parsing utilities. |
| **Presentation** | **Streamlit** (`v1.50+`) | Zero-sidebar institutional interface using top navigation (`st.navigation(..., position="top")`). |
| **Visualizations** | **Plotly** (`v5.18+`) | Interactive choropleths, grouped horizontal bar charts, and synchronized scatter plots. |
| **Design System** | **Tailored Dark Theme** | Curated palette (`#0F172A` Slate Dark, `#0284C7` Cyan Blue, `#10B981` Emerald, `#F59E0B` Amber) via `.streamlit/config.toml` and `app/utils/theme.py`. |

---

## 6. How to Run Locally

### Prerequisites
- Python 3.10, 3.11, or 3.12
- Git

### 1. Clone the Repository
```bash
git clone https://github.com/gaurav-619/Market-intelligence-platform.git
cd Market-intelligence-platform
```

### 2. Create and Activate Virtual Environment
```bash
# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1

# Linux / macOS
python -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the Application
```bash
streamlit run app/main.py
```
Open your browser at `http://localhost:8501`.

### 5. Run Automated Tests
```bash
python scripts/test_edge_cases.py
python scripts/verify_check.py
```

---

## 7. How to Deploy Live to the Web

The repository is configured for deployment with a self-contained 18.26 MB DuckDB database (no multi-gigabyte raw CSV uploads required).

### Option A: Streamlit Community Cloud (Live Production)

The application is configured for one-click deployment on [Streamlit Community Cloud](https://share.streamlit.io/). *(Update this link once your renamed app URL is live.)*

To deploy your own fork:
1. Fork or clone this repository to your GitHub account (`gaurav-619/Market-intelligence-platform`).
2. Log into [share.streamlit.io](https://share.streamlit.io/).
3. Select repo: `gaurav-619/Market-intelligence-platform`, Branch: `main`, Main file path: `app/main.py`.
4. Click **Deploy!**. Because `db/wind_intelligence.duckdb` is self-contained (18.26 MB), no external database server is needed.

---

### Option B: Docker Container Deployment

You can build and deploy the application as a standalone container:

```dockerfile
# Build Docker image
docker build -t wind-intelligence-platform .

# Run container
docker run -p 8501:8501 wind-intelligence-platform
```

---

## 8. Data Confidence Tiers

```
┌────────────────────────────────────────────────────────────────────────┐
│ TIER 1 — OFFICIAL REGULATORY REGISTRY (100% FACT-GRADE)                │
│ Sourced from Bundesnetzagentur Marktstammdatenregister (MaStR)         │
│ • Metered & planned grid assets (39,433 wind, 622 op / 40 planned BESS)│
│ • 93.05% operator resolution rate for operating commercial fleet       │
│ • Statutory § 25 EEG 20-year commissioning date calculations           │
│ • Cleared for direct citation in partner presentations & models        │
└────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ TIER 2 — COMPANY DISCLOSURES & PRESS ANNOUNCEMENTS (CLAIM-GRADE)       │
│ Sourced from corporate filings, interim reports, and press releases   │
│ • Unstructured text extracted via multilingual LLM pipelines           │
│ • Explicitly flagged with preliminary hedge warnings (e.g. 'rund')     │
│ • LOCKED from client citation until human auditor signs off in UI     │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 9. License & Regulatory Attribution

* **Regulatory Data Source:** *Bundesnetzagentur (BNetzA) Marktstammdatenregister (MaStR)*, licensed under [Data licence Germany – attribution – Version 2.0](https://www.govdata.de/dl-de/by-2-0).
* **Legal Citations:** *Gesetz für den Ausbau erneuerbarer Energien (Erneuerbare-Energien-Gesetz - EEG 2023)* and *Bundes-Immissionsschutzgesetz (BImSchG)*.
* **Codebase:** Institutional Prototype — Developed for due diligence and renewable portfolio intelligence.

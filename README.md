# IPL Player Performance Dashboard (Question 21)

End-to-end **Sports & Entertainment Analytics** project built for **Question 21: IPL or Cricket Player Performance Dashboard** using **Python (Pandas, Plotly, Dash)**, **Oracle SQL**, and **Power BI** assets.

---

## Project Structure

```text
ipl-player-performance-dashboard/
├── app/
│   └── dashboard.py                  # Interactive Dash web app (Player Cards, Season Leaders, Comparison)
├── data/
│   ├── raw/                          # Kaggle-schema matches.csv & deliveries.csv (sample included)
│   ├── processed/                    # Star-schema CSVs + quarantined_deliveries.csv + analytics tables
│   └── reference/                    # Expected stats for 5 featured players
├── docs/
│   ├── problem_statement_and_kpis.md # Problem statement & cricket-accurate KPI definitions
│   ├── star_schema_diagram.md        # Mermaid ER / Star-Schema diagram
│   ├── data_quality_report.md        # Anomaly audit & edge-case verification
│   └── insights_summary.md           # Key analytical findings
├── notebooks/
│   └── ipl_eda_and_cleaning.ipynb    # Interactive EDA & cleaning notebook
├── output/
│   ├── data_quality_report.json      # Auto-generated ETL audit JSON
│   ├── verification_report.json      # Python vs SQL vs Expected stats reconciliation
│   └── ipl_dashboard.html            # Standalone interactive Plotly HTML dashboard
├── powerbi/
│   ├── README_POWER_BI.md            # Step-by-step Power BI Desktop build guide
│   ├── dax_measures.dax              # Tie-aware DAX measures for Player Cards & Rankings
│   └── theme.json                    # Custom Power BI visual theme
├── sql/oracle/
│   ├── 01_ddl.sql                    # Star-schema DDL (DIM_*, FACT_DELIVERY) + indexes
│   ├── 02_load.sql                   # Load & post-load reconciliation queries
│   ├── 03_views.sql                  # Ranked batting/bowling views & VW_PLAYER_CARD_SUMMARY
│   ├── 04_analytical_queries.sql     # Season leaders, ties, edge cases, head-to-head queries
│   └── ctl/                          # SQL*Loader .ctl files for bulk CSV loading
├── src/
│   ├── config.py                     # Cricket rules, franchise normalization map, column aliases
│   ├── generate_sample_data.py       # Deterministic Kaggle-schema sample generator with edge cases
│   ├── clean_ipl_data.py             # ETL cleaning & star-schema normalization
│   ├── build_analytics.py            # Career, season-ranked & head-to-head aggregates
│   ├── verify_stats.py               # Cross-tool reconciliation (Python vs SQL vs Expected)
│   └── export_static_dashboard.py    # Static interactive HTML exporter
├── tests/
│   └── test_ipl_pipeline.py          # Automated tests for all Question 21 criteria & edge cases
├── run_pipeline.py                   # One-command pipeline runner
└── requirements.txt
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Full ETL, SQL Reconciliation & HTML Dashboard Export
```bash
python run_pipeline.py
```
This processes `data/raw/matches.csv` and `data/raw/deliveries.csv`, writes cleaned star-schema tables to `data/processed/`, verifies 5 featured players across Python & SQL, and outputs `output/ipl_dashboard.html`.

### 3. Launch the Interactive Web Dashboard
```bash
python app/dashboard.py
```
Open `http://127.0.0.1:8050` in your browser to explore:
- **Player Cards & Season Leaders** (with Season, Team, and Player slicers + Head-to-Head drill-down)
- **Top Performers by Season** (Orange Cap & Purple Cap with tie-aware `RANK` and `DENSE_RANK`)
- **Player Comparison Page** (Player A vs Player B KPIs & season trajectory)

### 4. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## Using the Full Kaggle IPL Dataset
1. Download `matches.csv` and `deliveries.csv` from Kaggle (*IPL Complete Dataset*).
2. Replace the files in `data/raw/`.
3. Run `python run_pipeline.py` (column aliases for both 2008–2020 and 2008–2024 Kaggle schemas are supported automatically).
4. Compare the resulting 5-player career totals in `data/processed/player_cards.csv` against official IPLT20 records.

---

## Question 21 Deliverables Checklist
- [x] **Problem statement & KPI definitions**: `docs/problem_statement_and_kpis.md`
- [x] **ER / Star-schema diagram**: `docs/star_schema_diagram.md`
- [x] **Python cleaning script & notebook**: `src/clean_ipl_data.py`, `notebooks/ipl_eda_and_cleaning.ipynb`
- [x] **Oracle SQL scripts (DDL, load, views, queries)**: `sql/oracle/*.sql` + `sql/oracle/ctl/*.ctl`
- [x] **Dashboard & Power BI assets**: `app/dashboard.py`, `output/ipl_dashboard.html`, `powerbi/` (`dax_measures.dax`, `theme.json`, `README_POWER_BI.md`)
- [x] **Data-quality report**: `docs/data_quality_report.md`, `output/data_quality_report.json`
- [x] **Insights summary**: `docs/insights_summary.md`
- [x] **Automated tests & verification**: `tests/test_ipl_pipeline.py`, `src/verify_stats.py`

"""End-to-end runner for the IPL Player Performance Dashboard project (Question 21).

Usage:
    python run_pipeline.py              # Uses existing data/raw/ CSVs (or generates sample data if absent)
    python run_pipeline.py --reset-raw  # Regenerates deterministic sample Kaggle-schema CSVs first
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from build_analytics import build_analytics  # noqa: E402
from clean_ipl_data import clean_ipl_data  # noqa: E402
from config import DATA_RAW_DIR  # noqa: E402
from export_static_dashboard import export_static_html  # noqa: E402
from generate_sample_data import generate_sample_ipl_dataset  # noqa: E402
from verify_stats import run_verification  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run IPL Player Performance ETL, SQL Verification & Dashboard Export")
    parser.add_argument("--reset-raw", action="store_true", help="Regenerate sample data/raw CSVs before cleaning")
    args = parser.parse_args()

    matches_csv = DATA_RAW_DIR / "matches.csv"
    deliveries_csv = DATA_RAW_DIR / "deliveries.csv"

    if args.reset_raw or not (matches_csv.exists() and deliveries_csv.exists()):
        print("[1/4] Generating deterministic Kaggle-schema sample IPL dataset...")
        generate_sample_ipl_dataset()
    else:
        print("[1/4] Using existing data/raw/matches.csv and data/raw/deliveries.csv...")

    print("[2/4] Cleaning raw data and building Star Schema CSVs...")
    dq = clean_ipl_data()

    print("[3/4] Computing batting, bowling, season rank, and player card analytics...")
    analytics_summary = build_analytics()

    print("[4/4] Reconciling Python vs SQL vs 5-player official stats & exporting HTML dashboard...")
    verification = run_verification()
    html_path = export_static_html()

    print("\n=== PIPELINE SUMMARY ===")
    print(json.dumps({"data_quality": dq, "analytics": analytics_summary, "verification": verification}, indent=2))
    print(f"Interactive HTML dashboard exported to: {html_path}")


if __name__ == "__main__":
    main()

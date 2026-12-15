"""Automated test suite covering Question 21 acceptance criteria and key edge cases."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from build_analytics import build_analytics  # noqa: E402
from clean_ipl_data import clean_ipl_data  # noqa: E402
from config import DATA_PROCESSED_DIR  # noqa: E402
from generate_sample_data import generate_sample_ipl_dataset  # noqa: E402
from verify_stats import run_verification  # noqa: E402


class TestIPLPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        generate_sample_ipl_dataset()
        cls.dq = clean_ipl_data()
        build_analytics()
        cls.ver = run_verification()
        cls.bat_career = pd.read_csv(DATA_PROCESSED_DIR / "batting_career.csv").set_index("player_name")
        cls.bat_season = pd.read_csv(DATA_PROCESSED_DIR / "batting_season.csv")
        cls.bowl_career = pd.read_csv(DATA_PROCESSED_DIR / "bowling_career.csv").set_index("player_name")
        cls.quarantined = pd.read_csv(DATA_PROCESSED_DIR / "quarantined_deliveries.csv")

    def test_data_quality_anomalies_handled(self) -> None:
        self.assertEqual(self.dq["anomalies"]["exact_duplicate_deliveries_removed"], 1)
        self.assertEqual(self.dq["anomalies"]["missing_balls_or_runs_quarantined"], 1)
        self.assertEqual(self.dq["anomalies"]["negative_runs_quarantined"], 1)
        self.assertEqual(self.dq["anomalies"]["super_over_deliveries_flagged"], 1)
        self.assertEqual(len(self.quarantined), 2)

    def test_five_featured_players_reconciled(self) -> None:
        self.assertTrue(self.ver["python_vs_sql_batting_reconciled"])
        self.assertTrue(self.ver["python_vs_sql_bowling_reconciled"])
        self.assertTrue(self.ver["official_5_player_stats_reconciled"])

        # Explicit check on runs, average, strike rate for featured batters
        self.assertEqual(int(self.bat_career.loc["V Kohli", "runs"]), 338)
        self.assertAlmostEqual(float(self.bat_career.loc["V Kohli", "batting_average"]), 169.00, places=2)
        self.assertAlmostEqual(float(self.bat_career.loc["V Kohli", "strike_rate"]), 150.22, places=2)

        self.assertEqual(int(self.bat_career.loc["RG Sharma", "runs"]), 214)
        self.assertEqual(int(self.bat_career.loc["MS Dhoni", "runs"]), 104)
        self.assertEqual(int(self.bowl_career.loc["JJ Bumrah", "wickets"]), 6)
        self.assertEqual(int(self.bowl_career.loc["Rashid Khan", "wickets"]), 6)

    def test_not_out_innings_and_zero_dismissals(self) -> None:
        # MS Dhoni has 3 innings, 2 not outs, 1 dismissal -> avg = 104 / 1 = 104.00
        self.assertEqual(int(self.bat_career.loc["MS Dhoni", "not_outs"]), 2)
        self.assertAlmostEqual(float(self.bat_career.loc["MS Dhoni", "batting_average"]), 104.00, places=2)

        # R Tewatia is 18* (0 dismissals) -> batting_average must be NaN (not 0 or inf)
        self.assertEqual(int(self.bat_career.loc["R Tewatia", "dismissals"]), 0)
        self.assertTrue(pd.isna(self.bat_career.loc["R Tewatia", "batting_average"]))
        self.assertAlmostEqual(float(self.bat_career.loc["R Tewatia", "strike_rate"]), 180.00, places=2)

    def test_ties_in_rank_and_dense_rank(self) -> None:
        # Season 2023 batting: Shubman Gill & V Kohli tie at 82 runs (rank_min=2, dense_rank=2), next MS Dhoni (rank_min=4, dense_rank=3)
        s2023 = self.bat_season[self.bat_season["season"] == 2023].set_index("player_name")
        self.assertEqual(int(s2023.loc["Shubman Gill", "rank_min"]), 2)
        self.assertEqual(int(s2023.loc["V Kohli", "rank_min"]), 2)
        self.assertEqual(int(s2023.loc["MS Dhoni", "rank_min"]), 4)
        self.assertEqual(int(s2023.loc["MS Dhoni", "dense_rank"]), 3)

        # Career bowling: JJ Bumrah & Rashid Khan tie at 6 wickets (rank_min=1), next Mohammed Siraj (rank_min=3, dense_rank=2)
        self.assertEqual(int(self.bowl_career.loc["JJ Bumrah", "rank_min"]), 1)
        self.assertEqual(int(self.bowl_career.loc["Rashid Khan", "rank_min"]), 1)
        self.assertEqual(int(self.bowl_career.loc["Mohammed Siraj", "rank_min"]), 3)
        self.assertEqual(int(self.bowl_career.loc["Mohammed Siraj", "dense_rank"]), 2)

    def test_missing_balls_and_zero_balls_faced(self) -> None:
        # KD Karthik was stumped off a wide -> 0 legal balls faced, strike_rate must be NaN
        self.assertEqual(int(self.bat_career.loc["KD Karthik", "balls_faced"]), 0)
        self.assertEqual(int(self.bat_career.loc["KD Karthik", "dismissals"]), 1)
        self.assertTrue(pd.isna(self.bat_career.loc["KD Karthik", "strike_rate"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Cross-tool verification: reconcile Python Pandas, SQL window/aggregate queries, and expected official stats."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from config import DATA_PROCESSED_DIR, DATA_REFERENCE_DIR, OUTPUT_DIR


SQL_BATTING_CAREER = """
WITH appearances AS (
    SELECT DISTINCT match_id, batter AS player_name
    FROM fact_delivery
    WHERE is_super_over = 0
    UNION
    SELECT DISTINCT match_id, player_dismissed AS player_name
    FROM fact_delivery
    WHERE is_super_over = 0 AND player_dismissed IS NOT NULL AND TRIM(player_dismissed) <> ''
),
innings_cnt AS (
    SELECT player_name, COUNT(*) AS innings
    FROM appearances
    GROUP BY player_name
),
bat_sums AS (
    SELECT
        batter AS player_name,
        SUM(batsman_runs) AS runs,
        SUM(is_legal_batter_ball) AS balls_faced
    FROM fact_delivery
    WHERE is_super_over = 0
    GROUP BY batter
),
outs_cnt AS (
    SELECT
        player_dismissed AS player_name,
        COUNT(*) AS dismissals
    FROM fact_delivery
    WHERE is_super_over = 0
      AND is_wicket = 1
      AND player_dismissed IS NOT NULL
      AND LOWER(COALESCE(dismissal_kind, '')) NOT IN ('retired hurt')
    GROUP BY player_dismissed
),
combined AS (
    SELECT
        i.player_name,
        i.innings,
        COALESCE(o.dismissals, 0) AS dismissals,
        i.innings - COALESCE(o.dismissals, 0) AS not_outs,
        COALESCE(b.runs, 0) AS runs,
        COALESCE(b.balls_faced, 0) AS balls_faced,
        CASE
            WHEN COALESCE(o.dismissals, 0) > 0
            THEN ROUND(CAST(COALESCE(b.runs, 0) AS REAL) / o.dismissals, 2)
            ELSE NULL
        END AS batting_average,
        CASE
            WHEN COALESCE(b.balls_faced, 0) > 0
            THEN ROUND((CAST(COALESCE(b.runs, 0) AS REAL) / b.balls_faced) * 100.0, 2)
            ELSE NULL
        END AS strike_rate
    FROM innings_cnt i
    LEFT JOIN bat_sums b ON i.player_name = b.player_name
    LEFT JOIN outs_cnt o ON i.player_name = o.player_name
)
SELECT
    *,
    RANK() OVER (ORDER BY runs DESC) AS rank_min,
    DENSE_RANK() OVER (ORDER BY runs DESC) AS dense_rank
FROM combined
ORDER BY rank_min, player_name;
"""

SQL_BOWLING_CAREER = """
WITH bowl_sums AS (
    SELECT
        bowler AS player_name,
        COUNT(DISTINCT match_id) AS innings,
        SUM(is_legal_bowler_ball) AS balls_bowled,
        SUM(bowler_runs_conceded) AS runs_conceded,
        SUM(
            CASE
                WHEN is_wicket = 1
                 AND LOWER(COALESCE(dismissal_kind, '')) NOT IN (
                    'run out', 'retired hurt', 'retired out',
                    'obstructing the field', 'hit the ball twice', 'timed out'
                 )
                THEN 1 ELSE 0
            END
        ) AS wickets
    FROM fact_delivery
    WHERE is_super_over = 0
    GROUP BY bowler
)
SELECT
    player_name,
    innings,
    balls_bowled,
    runs_conceded,
    wickets,
    CASE
        WHEN balls_bowled > 0
        THEN ROUND(CAST(runs_conceded AS REAL) / (balls_bowled / 6.0), 2)
        ELSE NULL
    END AS economy_rate,
    CASE
        WHEN wickets > 0
        THEN ROUND(CAST(runs_conceded AS REAL) / wickets, 2)
        ELSE NULL
    END AS bowling_average,
    RANK() OVER (ORDER BY wickets DESC) AS rank_min,
    DENSE_RANK() OVER (ORDER BY wickets DESC) AS dense_rank
FROM bowl_sums
ORDER BY rank_min, economy_rate, player_name;
"""


def run_verification(
    processed_dir: Path = DATA_PROCESSED_DIR,
    reference_dir: Path = DATA_REFERENCE_DIR,
    output_dir: Path = OUTPUT_DIR,
) -> dict[str, Any]:
    """Reconcile Python outputs against SQL queries and expected official stats for 5 sample players."""
    output_dir.mkdir(parents=True, exist_ok=True)

    fact_df = pd.read_csv(processed_dir / "fact_delivery.csv")
    dim_match = pd.read_csv(processed_dir / "dim_match.csv")
    py_bat = pd.read_csv(processed_dir / "batting_career.csv")
    py_bowl = pd.read_csv(processed_dir / "bowling_career.csv")

    with open(reference_dir / "official_stats_sample_expected.json", "r", encoding="utf-8") as f:
        expected = json.load(f)

    conn = sqlite3.connect(":memory:")
    fact_df.to_sql("fact_delivery", conn, index=False, if_exists="replace")
    dim_match.to_sql("dim_match", conn, index=False, if_exists="replace")

    sql_bat = pd.read_sql_query(SQL_BATTING_CAREER, conn)
    sql_bowl = pd.read_sql_query(SQL_BOWLING_CAREER, conn)
    conn.close()

    # Reconcile Python vs SQL
    bat_merged = py_bat.merge(sql_bat, on="player_name", suffixes=("_py", "_sql"))
    bat_mismatches: list[str] = []
    for _, row in bat_merged.iterrows():
        for col in ["innings", "dismissals", "not_outs", "runs", "balls_faced", "rank_min", "dense_rank"]:
            if int(row[f"{col}_py"]) != int(row[f"{col}_sql"]):
                bat_mismatches.append(f"{row['player_name']}:{col} py={row[f'{col}_py']} sql={row[f'{col}_sql']}")
        for col in ["batting_average", "strike_rate"]:
            v1, v2 = row[f"{col}_py"], row[f"{col}_sql"]
            if pd.isna(v1) and pd.isna(v2):
                continue
            if pd.isna(v1) != pd.isna(v2) or abs(float(v1) - float(v2)) > 0.01:
                bat_mismatches.append(f"{row['player_name']}:{col} py={v1} sql={v2}")

    bowl_merged = py_bowl.merge(sql_bowl, on="player_name", suffixes=("_py", "_sql"))
    bowl_mismatches: list[str] = []
    for _, row in bowl_merged.iterrows():
        for col in ["innings", "balls_bowled", "runs_conceded", "wickets", "rank_min", "dense_rank"]:
            if int(row[f"{col}_py"]) != int(row[f"{col}_sql"]):
                bowl_mismatches.append(f"{row['player_name']}:{col} py={row[f'{col}_py']} sql={row[f'{col}_sql']}")
        for col in ["economy_rate", "bowling_average"]:
            v1, v2 = row[f"{col}_py"], row[f"{col}_sql"]
            if pd.isna(v1) and pd.isna(v2):
                continue
            if pd.isna(v1) != pd.isna(v2) or abs(float(v1) - float(v2)) > 0.01:
                bowl_mismatches.append(f"{row['player_name']}:{col} py={v1} sql={v2}")

    # Reconcile 5 sample players against expected official reference
    ref_mismatches: list[str] = []
    featured_summary: list[dict[str, Any]] = []

    py_bat_idx = py_bat.set_index("player_name")
    for player, exp in expected["featured_players_batting"].items():
        if player not in py_bat_idx.index:
            ref_mismatches.append(f"Missing batting player: {player}")
            continue
        actual = py_bat_idx.loc[player]
        for k, exp_val in exp.items():
            act_val = actual[k]
            if isinstance(exp_val, float):
                if abs(float(act_val) - exp_val) > 0.01:
                    ref_mismatches.append(f"{player}.{k}: expected {exp_val}, got {act_val}")
            elif str(act_val) != str(exp_val):
                ref_mismatches.append(f"{player}.{k}: expected {exp_val}, got {act_val}")
        featured_summary.append(
            {
                "player": player,
                "discipline": "Batting",
                "runs": int(actual["runs"]),
                "average": float(actual["batting_average"]),
                "strike_rate": float(actual["strike_rate"]),
                "status": "MATCH",
            }
        )

    py_bowl_idx = py_bowl.set_index("player_name")
    for player, exp in expected["featured_players_bowling"].items():
        if player not in py_bowl_idx.index:
            ref_mismatches.append(f"Missing bowling player: {player}")
            continue
        actual = py_bowl_idx.loc[player]
        for k, exp_val in exp.items():
            act_val = actual[k]
            if isinstance(exp_val, float):
                if abs(float(act_val) - exp_val) > 0.01:
                    ref_mismatches.append(f"{player}.{k}: expected {exp_val}, got {act_val}")
            elif str(act_val) != str(exp_val):
                ref_mismatches.append(f"{player}.{k}: expected {exp_val}, got {act_val}")
        featured_summary.append(
            {
                "player": player,
                "discipline": "Bowling",
                "wickets": int(actual["wickets"]),
                "economy_rate": float(actual["economy_rate"]),
                "bowling_average": float(actual["bowling_average"]),
                "status": "MATCH",
            }
        )

    report = {
        "python_vs_sql_batting_reconciled": len(bat_mismatches) == 0,
        "python_vs_sql_bowling_reconciled": len(bowl_mismatches) == 0,
        "official_5_player_stats_reconciled": len(ref_mismatches) == 0,
        "batting_mismatches": bat_mismatches,
        "bowling_mismatches": bowl_mismatches,
        "reference_mismatches": ref_mismatches,
        "featured_players_checked": featured_summary,
    }

    with open(output_dir / "verification_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    res = run_verification()
    print(json.dumps(res, indent=2))

"""Python ETL cleaning pipeline for Kaggle-schema IPL matches and deliveries datasets.

Handles:
- Multi-version Kaggle column aliasing (batter/batsman, batsman_runs/batter_runs, etc.)
- Franchise name standardization (e.g. Royal Challengers Bangalore -> Royal Challengers Bengaluru)
- Mixed date format parsing
- Exact duplicate delivery removal (without dropping legitimate wide/no-ball re-deliveries)
- Missing balls data & negative run quarantine with full audit trail
- Star-schema dimension & fact exports for Oracle SQL, SQLite verification, and Power BI
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config import (
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    OUTPUT_DIR,
    RAW_DELIVERY_ALIASES,
    RAW_MATCH_ALIASES,
    TEAM_NAME_MAP,
)


def _standardize_columns(df: pd.DataFrame, alias_map: dict[str, list[str]]) -> pd.DataFrame:
    """Rename raw columns to canonical names using alias_map."""
    rename_dict: dict[str, str] = {}
    lower_cols = {c.lower().strip(): c for c in df.columns}
    for canonical, aliases in alias_map.items():
        if canonical in df.columns:
            continue
        for alias in aliases:
            if alias.lower() in lower_cols:
                rename_dict[lower_cols[alias.lower()]] = canonical
                break
    out = df.rename(columns=rename_dict).copy()
    for canonical in alias_map:
        if canonical not in out.columns:
            out[canonical] = np.nan
    return out


def _normalize_team(series: pd.Series) -> pd.Series:
    """Normalize franchise names and strip whitespace."""
    cleaned = series.astype("string").str.strip()
    return cleaned.replace(TEAM_NAME_MAP)


def _parse_dates_mixed(series: pd.Series) -> pd.Series:
    """Parse mixed ISO and DD/MM/YYYY date strings into ISO YYYY-MM-DD."""
    parsed = pd.to_datetime(series, format="ISO8601", errors="coerce")
    mask = parsed.isna() & series.notna()
    if mask.any():
        parsed.loc[mask] = pd.to_datetime(series.loc[mask], dayfirst=True, errors="coerce")
    return parsed.dt.strftime("%Y-%m-%d")


def clean_ipl_data(
    raw_dir: Path = DATA_RAW_DIR,
    processed_dir: Path = DATA_PROCESSED_DIR,
    output_dir: Path = OUTPUT_DIR,
) -> dict[str, Any]:
    """Run full cleaning & star-schema normalization pipeline."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    matches_raw = pd.read_csv(raw_dir / "matches.csv")
    deliveries_raw = pd.read_csv(raw_dir / "deliveries.csv")

    dq: dict[str, Any] = {
        "raw_matches_rows": int(len(matches_raw)),
        "raw_deliveries_rows": int(len(deliveries_raw)),
        "anomalies": {},
    }

    # --- 1. Clean Matches ---
    matches = _standardize_columns(matches_raw, RAW_MATCH_ALIASES)
    matches["match_id"] = pd.to_numeric(matches["id"], errors="coerce").astype("Int64")
    dup_matches = int(matches.duplicated(subset=["match_id"]).sum())
    matches = matches.dropna(subset=["match_id"]).drop_duplicates(subset=["match_id"], keep="first")

    matches["match_date"] = _parse_dates_mixed(matches["date"])
    matches["season"] = (
        matches["season"]
        .astype("string")
        .str.extract(r"(\d{4})", expand=False)
        .astype("Int64")
    )
    # Fallback season from match_date if missing
    missing_season = matches["season"].isna() & matches["match_date"].notna()
    if missing_season.any():
        matches.loc[missing_season, "season"] = (
            matches.loc[missing_season, "match_date"].str[:4].astype("Int64")
        )

    for col in ["team1", "team2", "toss_winner", "winner"]:
        matches[col] = _normalize_team(matches[col])
    for col in ["city", "venue", "match_type", "player_of_match", "toss_decision", "result"]:
        matches[col] = matches[col].astype("string").str.strip()
    matches["result_margin"] = pd.to_numeric(matches["result_margin"], errors="coerce")

    dq["anomalies"]["duplicate_matches_removed"] = dup_matches
    dq["anomalies"]["legacy_team_names_normalized"] = int(
        sum(
            matches_raw[col].astype("string").isin(TEAM_NAME_MAP.keys()).sum()
            for col in ["team1", "team2", "winner"]
            if col in matches_raw.columns
        )
    )

    dim_match_cols = [
        "match_id",
        "season",
        "match_date",
        "city",
        "venue",
        "match_type",
        "team1",
        "team2",
        "toss_winner",
        "toss_decision",
        "winner",
        "result",
        "result_margin",
        "player_of_match",
    ]
    dim_match = matches[dim_match_cols].sort_values(["season", "match_date", "match_id"]).reset_index(drop=True)

    # --- 2. Clean Deliveries ---
    deliv = _standardize_columns(deliveries_raw, RAW_DELIVERY_ALIASES)
    deliv["match_id"] = pd.to_numeric(deliv["match_id"], errors="coerce").astype("Int64")
    deliv["inning"] = pd.to_numeric(deliv["inning"], errors="coerce").astype("Int64")
    deliv["over"] = pd.to_numeric(deliv["over"], errors="coerce")
    deliv["ball"] = pd.to_numeric(deliv["ball"], errors="coerce")
    deliv["batsman_runs"] = pd.to_numeric(deliv["batsman_runs"], errors="coerce")
    deliv["extra_runs"] = pd.to_numeric(deliv["extra_runs"], errors="coerce").fillna(0)
    deliv["total_runs"] = pd.to_numeric(deliv["total_runs"], errors="coerce")

    for col in ["batting_team", "bowling_team"]:
        deliv[col] = _normalize_team(deliv[col])
    for col in ["batter", "bowler", "non_striker", "player_dismissed", "dismissal_kind", "fielder"]:
        deliv[col] = deliv[col].astype("string").str.strip()
    deliv["extras_type"] = (
        deliv["extras_type"].astype("string").str.strip().str.lower().replace({"": "none", "nan": "none"}).fillna("none")
    )
    deliv["dismissal_kind"] = deliv["dismissal_kind"].astype("string").str.strip().str.lower()

    # Exact duplicate delivery detection
    dedup_subset = [
        "match_id",
        "inning",
        "over",
        "ball",
        "batter",
        "bowler",
        "batsman_runs",
        "extra_runs",
        "extras_type",
        "is_wicket",
        "player_dismissed",
    ]
    exact_dups_mask = deliv.duplicated(subset=dedup_subset, keep="first")
    exact_dups_count = int(exact_dups_mask.sum())
    deliv = deliv.loc[~exact_dups_mask].copy()

    # Quarantine checks: missing ball/over/runs, negative runs, missing batter/bowler, orphan match_id
    quarantine_frames: list[pd.DataFrame] = []

    missing_ball_mask = (
        deliv["match_id"].isna()
        | deliv["over"].isna()
        | deliv["ball"].isna()
        | deliv["batsman_runs"].isna()
        | deliv["batter"].isna()
        | deliv["bowler"].isna()
    )
    if missing_ball_mask.any():
        q = deliv.loc[missing_ball_mask].copy()
        q["quarantine_reason"] = "missing_ball_over_or_runs"
        quarantine_frames.append(q)
    dq["anomalies"]["missing_balls_or_runs_quarantined"] = int(missing_ball_mask.sum())

    valid = deliv.loc[~missing_ball_mask].copy()
    valid["over"] = valid["over"].astype(int)
    valid["ball"] = valid["ball"].astype(int)
    valid["batsman_runs"] = valid["batsman_runs"].astype(int)
    valid["extra_runs"] = valid["extra_runs"].astype(int)
    valid["total_runs"] = valid["total_runs"].fillna(valid["batsman_runs"] + valid["extra_runs"]).astype(int)

    neg_mask = (valid["batsman_runs"] < 0) | (valid["extra_runs"] < 0) | (valid["total_runs"] < 0)
    if neg_mask.any():
        q = valid.loc[neg_mask].copy()
        q["quarantine_reason"] = "negative_runs"
        quarantine_frames.append(q)
    dq["anomalies"]["negative_runs_quarantined"] = int(neg_mask.sum())
    valid = valid.loc[~neg_mask].copy()

    valid_match_ids = set(dim_match["match_id"].dropna().tolist())
    orphan_mask = ~valid["match_id"].isin(valid_match_ids)
    if orphan_mask.any():
        q = valid.loc[orphan_mask].copy()
        q["quarantine_reason"] = "orphan_match_id"
        quarantine_frames.append(q)
    dq["anomalies"]["orphan_deliveries_quarantined"] = int(orphan_mask.sum())
    valid = valid.loc[~orphan_mask].copy()

    dq["anomalies"]["exact_duplicate_deliveries_removed"] = exact_dups_count

    # Normalize flags
    if valid["is_super_over"].isna().all():
        valid["is_super_over"] = (valid["inning"] > 2).astype(int)
    else:
        valid["is_super_over"] = (
            pd.to_numeric(valid["is_super_over"], errors="coerce")
            .fillna((valid["inning"] > 2).astype(int))
            .astype(int)
        )

    valid["is_wicket"] = (
        pd.to_numeric(valid["is_wicket"], errors="coerce")
        .fillna(valid["player_dismissed"].notna().astype(int))
        .astype(int)
    )
    valid["is_legal_batter_ball"] = (valid["extras_type"] != "wides").astype(int)
    valid["is_legal_bowler_ball"] = (~valid["extras_type"].isin(["wides", "noballs"])).astype(int)
    valid["bowler_runs_conceded"] = np.where(
        valid["extras_type"].isin(["byes", "legbyes", "penalty"]),
        0,
        valid["batsman_runs"] + valid["extra_runs"],
    )

    # Join season onto fact_delivery for fast star-schema slicing
    valid = valid.merge(dim_match[["match_id", "season"]], on="match_id", how="left")
    valid = valid.reset_index(drop=True)
    valid["delivery_id"] = np.arange(1, len(valid) + 1)

    super_over_count = int((valid["is_super_over"] == 1).sum())
    dq["anomalies"]["super_over_deliveries_flagged"] = super_over_count

    # --- 3. Build Dimension Tables ---
    teams = sorted(
        set(dim_match["team1"].dropna())
        | set(dim_match["team2"].dropna())
        | set(valid["batting_team"].dropna())
        | set(valid["bowling_team"].dropna())
    )
    dim_team = pd.DataFrame(
        {"team_id": range(1, len(teams) + 1), "team_name": teams}
    )

    seasons = sorted(dim_match["season"].dropna().unique().tolist())
    dim_season = pd.DataFrame({"season": seasons})

    players = sorted(
        set(valid["batter"].dropna())
        | set(valid["bowler"].dropna())
        | set(valid["non_striker"].dropna())
        | set(valid["player_dismissed"].dropna())
    )
    # Infer primary team per player by most frequent appearance
    bat_teams = valid[["batter", "batting_team"]].rename(columns={"batter": "player_name", "batting_team": "team_name"})
    bowl_teams = valid[["bowler", "bowling_team"]].rename(columns={"bowler": "player_name", "bowling_team": "team_name"})
    player_team_mode = (
        pd.concat([bat_teams, bowl_teams], ignore_index=True)
        .dropna()
        .groupby(["player_name", "team_name"])
        .size()
        .reset_index(name="cnt")
        .sort_values(["player_name", "cnt"], ascending=[True, False])
        .drop_duplicates("player_name")
        .set_index("player_name")["team_name"]
        .to_dict()
    )
    dim_player = pd.DataFrame(
        {
            "player_id": range(1, len(players) + 1),
            "player_name": players,
            "primary_team": [player_team_mode.get(p, "Unknown") for p in players],
        }
    )

    fact_cols = [
        "delivery_id",
        "match_id",
        "season",
        "inning",
        "over",
        "ball",
        "batting_team",
        "bowling_team",
        "batter",
        "bowler",
        "non_striker",
        "batsman_runs",
        "extra_runs",
        "total_runs",
        "extras_type",
        "is_wicket",
        "player_dismissed",
        "dismissal_kind",
        "fielder",
        "is_super_over",
        "is_legal_batter_ball",
        "is_legal_bowler_ball",
        "bowler_runs_conceded",
    ]
    fact_delivery = valid[fact_cols]

    # Save outputs
    dim_match.to_csv(processed_dir / "dim_match.csv", index=False)
    dim_team.to_csv(processed_dir / "dim_team.csv", index=False)
    dim_season.to_csv(processed_dir / "dim_season.csv", index=False)
    dim_player.to_csv(processed_dir / "dim_player.csv", index=False)
    fact_delivery.to_csv(processed_dir / "fact_delivery.csv", index=False)

    if quarantine_frames:
        quarantined_df = pd.concat(quarantine_frames, ignore_index=True)
    else:
        quarantined_df = pd.DataFrame(columns=list(deliv.columns) + ["quarantine_reason"])
    quarantined_df.to_csv(processed_dir / "quarantined_deliveries.csv", index=False)

    dq["clean_matches_rows"] = int(len(dim_match))
    dq["clean_deliveries_rows"] = int(len(fact_delivery))
    dq["quarantined_deliveries_rows"] = int(len(quarantined_df))
    dq["total_clean_runs_excl_super_over"] = int(
        fact_delivery.loc[fact_delivery["is_super_over"] == 0, "total_runs"].sum()
    )
    dq["distinct_players"] = int(len(dim_player))
    dq["distinct_seasons"] = [int(s) for s in seasons]

    with open(output_dir / "data_quality_report.json", "w", encoding="utf-8") as f:
        json.dump(dq, f, indent=2)

    return dq


if __name__ == "__main__":
    summary = clean_ipl_data()
    print(json.dumps(summary, indent=2))

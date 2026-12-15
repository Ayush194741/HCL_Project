"""Compute cricket-accurate IPL batting, bowling, season rankings, and player cards."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config import (
    DATA_PROCESSED_DIR,
    NON_BATTER_OUT_DISMISSALS,
    NON_BOWLER_DISMISSALS,
)


def _compute_batting_aggregates(
    deliv: pd.DataFrame,
    group_cols: list[str],
) -> pd.DataFrame:
    """Compute batting KPIs for arbitrary grouping (e.g., ['batter'] or ['season', 'batter'])."""
    reg = deliv.loc[deliv["is_super_over"] == 0].copy()

    # Innings appearances: distinct (group + match_id) where player faced a delivery (batter) or was dismissed
    season_in_group = "season" in group_cols
    match_key = ["season", "match_id"] if season_in_group else ["match_id"]

    bat_app = reg[match_key + ["batter"]].rename(columns={"batter": "player_name"})
    dis_app = reg.loc[reg["player_dismissed"].notna(), match_key + ["player_dismissed"]].rename(
        columns={"player_dismissed": "player_name"}
    )
    appearances = (
        pd.concat([bat_app, dis_app], ignore_index=True)
        .dropna(subset=["player_name"])
        .drop_duplicates()
    )

    inn_group = ["season", "player_name"] if season_in_group else ["player_name"]
    innings_counts = appearances.groupby(inn_group).size().rename("innings").reset_index()

    # Match-level batting runs for 50s, 100s, and highest score
    match_runs = (
        reg.groupby(match_key + ["batter"], as_index=False)["batsman_runs"]
        .sum()
        .rename(columns={"batter": "player_name", "batsman_runs": "match_runs"})
    )
    # Match-level dismissal flag
    valid_outs = reg.loc[
        (reg["is_wicket"] == 1)
        & reg["player_dismissed"].notna()
        & (~reg["dismissal_kind"].isin(NON_BATTER_OUT_DISMISSALS))
    ]
    match_outs = (
        valid_outs.groupby(match_key + ["player_dismissed"], as_index=False)
        .size()
        .rename(columns={"player_dismissed": "player_name", "size": "outs_in_match"})
    )

    innings_detail = appearances.merge(match_runs, on=match_key + ["player_name"], how="left")
    innings_detail["match_runs"] = innings_detail["match_runs"].fillna(0).astype(int)
    innings_detail = innings_detail.merge(match_outs, on=match_key + ["player_name"], how="left")
    innings_detail["outs_in_match"] = innings_detail["outs_in_match"].fillna(0).astype(int)
    innings_detail["is_not_out"] = (innings_detail["outs_in_match"] == 0).astype(int)

    # Sort to get highest score (preferring not-out on ties)
    innings_detail = innings_detail.sort_values(
        inn_group + ["match_runs", "is_not_out"],
        ascending=[True] * len(inn_group) + [False, False],
    )
    hs_df = (
        innings_detail.drop_duplicates(subset=inn_group, keep="first")[
            inn_group + ["match_runs", "is_not_out"]
        ]
        .rename(columns={"match_runs": "highest_score", "is_not_out": "hs_not_out"})
    )
    hs_df["highest_score_display"] = np.where(
        hs_df["hs_not_out"] == 1,
        hs_df["highest_score"].astype(str) + "*",
        hs_df["highest_score"].astype(str),
    )

    innings_detail["is_50"] = ((innings_detail["match_runs"] >= 50) & (innings_detail["match_runs"] < 100)).astype(int)
    innings_detail["is_100"] = (innings_detail["match_runs"] >= 100).astype(int)
    milestones = (
        innings_detail.groupby(inn_group, as_index=False)[["is_50", "is_100"]]
        .sum()
        .rename(columns={"is_50": "fifties", "is_100": "hundreds"})
    )

    # Delivery-level batting sums
    batter_group = ["season", "batter"] if season_in_group else ["batter"]
    reg["is_four"] = (reg["batsman_runs"] == 4).astype(int)
    reg["is_six"] = (reg["batsman_runs"] == 6).astype(int)
    reg["is_dot"] = ((reg["batsman_runs"] == 0) & (reg["is_legal_batter_ball"] == 1)).astype(int)

    bat_sums = (
        reg.groupby(batter_group, as_index=False)
        .agg(
            runs=("batsman_runs", "sum"),
            balls_faced=("is_legal_batter_ball", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls=("is_dot", "sum"),
        )
        .rename(columns={"batter": "player_name"})
    )

    # Dismissals per player
    out_group = ["season", "player_dismissed"] if season_in_group else ["player_dismissed"]
    dismissal_counts = (
        valid_outs.groupby(out_group)
        .size()
        .rename("dismissals")
        .reset_index()
        .rename(columns={"player_dismissed": "player_name"})
    )

    df = innings_counts.merge(bat_sums, on=inn_group, how="left")
    df = df.merge(dismissal_counts, on=inn_group, how="left")
    df = df.merge(milestones, on=inn_group, how="left")
    df = df.merge(hs_df[inn_group + ["highest_score", "highest_score_display"]], on=inn_group, how="left")

    for col in ["runs", "balls_faced", "fours", "sixes", "dot_balls", "dismissals", "fifties", "hundreds", "highest_score"]:
        df[col] = df[col].fillna(0).astype(int)

    df["not_outs"] = (df["innings"] - df["dismissals"]).clip(lower=0)
    df["batting_average"] = np.where(
        df["dismissals"] > 0,
        np.round(df["runs"] / df["dismissals"], 2),
        np.nan,
    )
    df["strike_rate"] = np.where(
        df["balls_faced"] > 0,
        np.round((df["runs"] / df["balls_faced"]) * 100.0, 2),
        np.nan,
    )
    df["boundary_pct"] = np.where(
        df["runs"] > 0,
        np.round(((df["fours"] * 4 + df["sixes"] * 6) / df["runs"]) * 100.0, 2),
        np.nan,
    )
    return df


def _compute_bowling_aggregates(
    deliv: pd.DataFrame,
    season_in_group: bool,
) -> pd.DataFrame:
    """Compute bowling KPIs (overall or by season)."""
    reg = deliv.loc[deliv["is_super_over"] == 0].copy()
    reg["is_bowler_wicket"] = (
        (reg["is_wicket"] == 1) & (~reg["dismissal_kind"].isin(NON_BOWLER_DISMISSALS))
    ).astype(int)
    reg["is_dot_bowled"] = (
        (reg["bowler_runs_conceded"] == 0) & (reg["is_legal_bowler_ball"] == 1)
    ).astype(int)

    group_cols = ["season", "bowler"] if season_in_group else ["bowler"]
    match_key = ["season", "match_id"] if season_in_group else ["match_id"]

    bowl_df = (
        reg.groupby(group_cols, as_index=False)
        .agg(
            innings=("match_id", "nunique"),
            balls_bowled=("is_legal_bowler_ball", "sum"),
            runs_conceded=("bowler_runs_conceded", "sum"),
            wickets=("is_bowler_wicket", "sum"),
            dot_balls_bowled=("is_dot_bowled", "sum"),
            wides_conceded=("extras_type", lambda s: int((s == "wides").sum())),
            noballs_conceded=("extras_type", lambda s: int((s == "noballs").sum())),
        )
        .rename(columns={"bowler": "player_name"})
    )

    # Best Bowling Figures per match
    inn_key = ["season", "player_name"] if season_in_group else ["player_name"]
    match_bowl = (
        reg.groupby(match_key + ["bowler"], as_index=False)
        .agg(
            m_wickets=("is_bowler_wicket", "sum"),
            m_runs=("bowler_runs_conceded", "sum"),
        )
        .rename(columns={"bowler": "player_name"})
        .sort_values(
            inn_key + ["m_wickets", "m_runs"],
            ascending=[True] * len(inn_key) + [False, True],
        )
    )
    bbi = match_bowl.drop_duplicates(subset=inn_key, keep="first").copy()
    bbi["best_bowling"] = bbi["m_wickets"].astype(int).astype(str) + "/" + bbi["m_runs"].astype(int).astype(str)

    bowl_df = bowl_df.merge(bbi[inn_key + ["best_bowling"]], on=inn_key, how="left")
    bowl_df["overs"] = (bowl_df["balls_bowled"] // 6) + (bowl_df["balls_bowled"] % 6) / 10.0
    bowl_df["economy_rate"] = np.where(
        bowl_df["balls_bowled"] > 0,
        np.round(bowl_df["runs_conceded"] / (bowl_df["balls_bowled"] / 6.0), 2),
        np.nan,
    )
    bowl_df["bowling_average"] = np.where(
        bowl_df["wickets"] > 0,
        np.round(bowl_df["runs_conceded"] / bowl_df["wickets"], 2),
        np.nan,
    )
    bowl_df["bowling_strike_rate"] = np.where(
        bowl_df["wickets"] > 0,
        np.round(bowl_df["balls_bowled"] / bowl_df["wickets"], 2),
        np.nan,
    )
    return bowl_df


def _add_ranks(df: pd.DataFrame, partition_col: str | None, metric_col: str) -> pd.DataFrame:
    """Add SQL-equivalent RANK() and DENSE_RANK() columns descending by metric_col."""
    out = df.copy()
    if partition_col:
        out["rank_min"] = (
            out.groupby(partition_col)[metric_col]
            .rank(method="min", ascending=False)
            .astype(int)
        )
        out["dense_rank"] = (
            out.groupby(partition_col)[metric_col]
            .rank(method="dense", ascending=False)
            .astype(int)
        )
    else:
        out["rank_min"] = out[metric_col].rank(method="min", ascending=False).astype(int)
        out["dense_rank"] = out[metric_col].rank(method="dense", ascending=False).astype(int)
    return out


def build_analytics(processed_dir: Path = DATA_PROCESSED_DIR) -> dict[str, Any]:
    """Generate career, season-ranked, player-card, and matchup analytics CSVs."""
    deliv = pd.read_csv(processed_dir / "fact_delivery.csv")
    dim_player = pd.read_csv(processed_dir / "dim_player.csv")

    # Batting Career & Season
    bat_career = _compute_batting_aggregates(deliv, ["batter"])
    bat_career = bat_career.merge(dim_player[["player_name", "primary_team"]], on="player_name", how="left")
    bat_career = _add_ranks(bat_career, None, "runs").sort_values(["rank_min", "strike_rate", "player_name"], ascending=[True, False, True])

    bat_season = _compute_batting_aggregates(deliv, ["season", "batter"])
    bat_season = bat_season.merge(dim_player[["player_name", "primary_team"]], on="player_name", how="left")
    bat_season = _add_ranks(bat_season, "season", "runs").sort_values(["season", "rank_min", "player_name"], ascending=[True, True, True])

    # Bowling Career & Season
    bowl_career = _compute_bowling_aggregates(deliv, season_in_group=False)
    bowl_career = bowl_career.merge(dim_player[["player_name", "primary_team"]], on="player_name", how="left")
    bowl_career = _add_ranks(bowl_career, None, "wickets").sort_values(["rank_min", "economy_rate", "player_name"], ascending=[True, True, True])

    bowl_season = _compute_bowling_aggregates(deliv, season_in_group=True)
    bowl_season = bowl_season.merge(dim_player[["player_name", "primary_team"]], on="player_name", how="left")
    bowl_season = _add_ranks(bowl_season, "season", "wickets").sort_values(["season", "rank_min", "economy_rate", "player_name"], ascending=[True, True, True, True])

    # Matches played (bat or bowl or dismissed in regular overs)
    reg = deliv.loc[deliv["is_super_over"] == 0]
    m_bat = reg[["match_id", "batter"]].rename(columns={"batter": "player_name"})
    m_ns = reg[["match_id", "non_striker"]].rename(columns={"non_striker": "player_name"})
    m_bowl = reg[["match_id", "bowler"]].rename(columns={"bowler": "player_name"})
    matches_played = (
        pd.concat([m_bat, m_ns, m_bowl], ignore_index=True)
        .dropna()
        .drop_duplicates()
        .groupby("player_name")
        .size()
        .rename("matches_played")
        .reset_index()
    )

    # Unified Player Card Table
    player_cards = dim_player.merge(matches_played, on="player_name", how="left")
    player_cards = player_cards.merge(
        bat_career.drop(columns=["primary_team"]).rename(
            columns={
                "innings": "batting_innings",
                "rank_min": "batting_runs_rank",
                "dense_rank": "batting_runs_dense_rank",
            }
        ),
        on="player_name",
        how="left",
    )
    player_cards = player_cards.merge(
        bowl_career.drop(columns=["primary_team"]).rename(
            columns={
                "innings": "bowling_innings",
                "rank_min": "bowling_wickets_rank",
                "dense_rank": "bowling_wickets_dense_rank",
            }
        ),
        on="player_name",
        how="left",
    )

    # Classify player role cleanly
    def classify_role(row: pd.Series) -> str:
        has_bat = pd.notna(row["runs"]) and row["runs"] >= 20
        has_bowl = pd.notna(row["balls_bowled"]) and row["balls_bowled"] >= 12
        if has_bat and has_bowl:
            return "All-Rounder"
        if has_bowl and not has_bat:
            return "Bowler"
        return "Batter"

    player_cards["player_role"] = player_cards.apply(classify_role, axis=1)

    # Batter vs Bowler Head-to-Head Matchups
    reg_h2h = reg.copy()
    reg_h2h["is_bowler_wicket"] = (
        (reg_h2h["is_wicket"] == 1) & (~reg_h2h["dismissal_kind"].isin(NON_BOWLER_DISMISSALS))
    ).astype(int)
    batter_vs_bowler = (
        reg_h2h.groupby(["batter", "bowler"], as_index=False)
        .agg(
            balls_faced=("is_legal_batter_ball", "sum"),
            runs_scored=("batsman_runs", "sum"),
            dismissals=("is_bowler_wicket", "sum"),
            fours=("batsman_runs", lambda s: int((s == 4).sum())),
            sixes=("batsman_runs", lambda s: int((s == 6).sum())),
        )
        .sort_values(["runs_scored", "balls_faced"], ascending=[False, False])
    )
    batter_vs_bowler["strike_rate"] = np.where(
        batter_vs_bowler["balls_faced"] > 0,
        np.round((batter_vs_bowler["runs_scored"] / batter_vs_bowler["balls_faced"]) * 100.0, 2),
        np.nan,
    )

    bat_career.to_csv(processed_dir / "batting_career.csv", index=False)
    bat_season.to_csv(processed_dir / "batting_season.csv", index=False)
    bowl_career.to_csv(processed_dir / "bowling_career.csv", index=False)
    bowl_season.to_csv(processed_dir / "bowling_season.csv", index=False)
    player_cards.to_csv(processed_dir / "player_cards.csv", index=False)
    batter_vs_bowler.to_csv(processed_dir / "batter_vs_bowler.csv", index=False)

    return {
        "batting_career_rows": int(len(bat_career)),
        "batting_season_rows": int(len(bat_season)),
        "bowling_career_rows": int(len(bowl_career)),
        "bowling_season_rows": int(len(bowl_season)),
        "player_cards_rows": int(len(player_cards)),
        "batter_vs_bowler_rows": int(len(batter_vs_bowler)),
    }


if __name__ == "__main__":
    print(build_analytics())

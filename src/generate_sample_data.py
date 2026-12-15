"""Generate a deterministic, Kaggle-schema IPL sample dataset with realistic data anomalies.

This ensures the project runs out-of-the-box without needing a manual Kaggle download,
while remaining 100% compatible with the official Kaggle IPL Complete Dataset
(`matches.csv` and `deliveries.csv`).

It deliberately injects edge cases required by Question 21:
- Not-out innings (including a player with 0 dismissals)
- Exact ties in season batting runs and bowling wickets
- Missing ball/over/batsman_runs fields, duplicate delivery rows, negative runs
- Legacy franchise names (e.g. Royal Challengers Bangalore -> Royal Challengers Bengaluru)
- Wides, no-balls, byes, legbyes, run-outs, and super-over deliveries
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import pandas as pd

from config import DATA_RAW_DIR


def _realistic_sequence(target_runs: int, balls: int) -> list[int]:
    """Generate a deterministic, realistic T20 ball-by-ball run sequence summing to target_runs."""
    if balls <= 0:
        return []
    seq = [0] * balls
    # Place 6s, 4s, 2s, 1s deterministically to hit exact target_runs
    rem = target_runs
    idx = 0
    # First pass: boundaries spaced out realistically
    while rem >= 6 and idx < balls:
        if idx % 6 == 2 and rem >= 10:
            seq[idx] = 6
            rem -= 6
        elif idx % 4 == 0 and rem >= 6:
            seq[idx] = 4
            rem -= 4
        idx += 1
    # Second pass: fill remaining runs with 1s, 2s, 4s, 6s
    pass_num = 0
    while rem > 0:
        pos = (pass_num * 3 + 1) % balls
        if seq[pos] == 0:
            add = 4 if rem >= 12 else (2 if rem >= 3 else 1)
            seq[pos] = add
            rem -= add
        elif seq[pos] < 6:
            room = 6 - seq[pos]
            add = min(room, rem, 2 if rem > 2 else 1)
            seq[pos] += add
            rem -= add
        pass_num += 1
        if pass_num > balls * 10:
            # fallback exact adjustment on last ball
            seq[-1] += rem
            rem = 0
    return seq


def _make_deliveries_for_batter(
    match_id: int,
    inning: int,
    batting_team: str,
    bowling_team: str,
    batter: str,
    non_striker: str,
    bowler: str,
    start_over: int,
    runs_sequence: list[int],
    not_out: bool = False,
    dismissal_kind: str = "caught",
    fielder: str = "RA Jadeja",
    include_wide: bool = False,
    include_noball: bool = False,
    include_bye: bool = False,
) -> list[dict[str, Any]]:
    """Build deterministic legal + extra deliveries for a batter's innings."""
    rows: list[dict[str, Any]] = []
    over = start_over
    ball = 1

    def add_row(
        batsman_runs: int,
        extra_runs: int = 0,
        extras_type: str | None = None,
        is_wicket: int = 0,
        player_dismissed: str | None = None,
        d_kind: str | None = None,
        d_fielder: str | None = None,
        is_super_over: int = 0,
    ) -> None:
        nonlocal over, ball
        rows.append(
            {
                "match_id": match_id,
                "inning": inning,
                "batting_team": batting_team,
                "bowling_team": bowling_team,
                "over": over,
                "ball": ball,
                "batter": batter,
                "bowler": bowler,
                "non_striker": non_striker,
                "batsman_runs": batsman_runs,
                "extra_runs": extra_runs,
                "total_runs": batsman_runs + extra_runs,
                "extras_type": extras_type,
                "is_wicket": is_wicket,
                "player_dismissed": player_dismissed,
                "dismissal_kind": d_kind,
                "fielder": d_fielder,
                "is_super_over": is_super_over,
            }
        )
        ball += 1
        if ball > 6:
            ball = 1
            over += 1

    if include_wide:
        add_row(0, extra_runs=1, extras_type="wides")

    if include_noball:
        add_row(1, extra_runs=1, extras_type="noballs")

    if include_bye:
        add_row(0, extra_runs=1, extras_type="byes")

    for idx, r in enumerate(runs_sequence):
        is_last = idx == len(runs_sequence) - 1
        if is_last and not not_out:
            add_row(
                r,
                is_wicket=1,
                player_dismissed=batter,
                d_kind=dismissal_kind,
                d_fielder=fielder if dismissal_kind in {"caught", "run out", "stumped"} else None,
            )
        else:
            add_row(r)

    return rows


def generate_sample_ipl_dataset(raw_dir: Path = DATA_RAW_DIR) -> tuple[Path, Path]:
    """Create `matches.csv` and `deliveries.csv` in `raw_dir`."""
    raw_dir.mkdir(parents=True, exist_ok=True)

    matches = [
        # Season 2022
        {
            "id": 1304047,
            "season": "2022",
            "city": "Mumbai",
            "date": "2022-04-02",
            "match_type": "League",
            "player_of_match": "V Kohli",
            "venue": "Wankhede Stadium, Mumbai",
            "team1": "Royal Challengers Bangalore",
            "team2": "Mumbai Indians",
            "toss_winner": "Mumbai Indians",
            "toss_decision": "field",
            "winner": "Royal Challengers Bangalore",
            "result": "runs",
            "result_margin": 18,
        },
        {
            "id": 1304055,
            "season": "2022",
            "city": "Pune",
            "date": "2022-04-09",
            "match_type": "League",
            "player_of_match": "MS Dhoni",
            "venue": "Maharashtra Cricket Association Stadium, Pune",
            "team1": "Chennai Super Kings",
            "team2": "Gujarat Titans",
            "toss_winner": "Chennai Super Kings",
            "toss_decision": "bat",
            "winner": "Chennai Super Kings",
            "result": "runs",
            "result_margin": 12,
        },
        {
            "id": 1304068,
            "season": "2022",
            "city": "Ahmedabad",
            "date": "2022-05-15",
            "match_type": "League",
            "player_of_match": "Rashid Khan",
            "venue": "Narendra Modi Stadium, Ahmedabad",
            "team1": "Gujarat Titans",
            "team2": "Royal Challengers Bangalore",
            "toss_winner": "Gujarat Titans",
            "toss_decision": "field",
            "winner": "Gujarat Titans",
            "result": "wickets",
            "result_margin": 5,
        },
        # Season 2023
        {
            "id": 1359475,
            "season": "2023",
            "city": "Bengaluru",
            "date": "02/04/2023",
            "match_type": "League",
            "player_of_match": "V Kohli",
            "venue": "M Chinnaswamy Stadium, Bengaluru",
            "team1": "Royal Challengers Bengaluru",
            "team2": "Mumbai Indians",
            "toss_winner": "Royal Challengers Bengaluru",
            "toss_decision": "field",
            "winner": "Royal Challengers Bengaluru",
            "result": "wickets",
            "result_margin": 8,
        },
        {
            "id": 1359486,
            "season": "2023",
            "city": "Chennai",
            "date": "2023-04-08",
            "match_type": "League",
            "player_of_match": "JJ Bumrah",
            "venue": "MA Chidambaram Stadium, Chennai",
            "team1": "Chennai Super Kings",
            "team2": "Mumbai Indians",
            "toss_winner": "Mumbai Indians",
            "toss_decision": "field",
            "winner": "Mumbai Indians",
            "result": "wickets",
            "result_margin": 6,
        },
        {
            "id": 1359501,
            "season": "2023",
            "city": "Ahmedabad",
            "date": "2023-04-25",
            "match_type": "League",
            "player_of_match": "Shubman Gill",
            "venue": "Narendra Modi Stadium, Ahmedabad",
            "team1": "Gujarat Titans",
            "team2": "Delhi Daredevils",
            "toss_winner": "Delhi Daredevils",
            "toss_decision": "bat",
            "winner": "Gujarat Titans",
            "result": "wickets",
            "result_margin": 7,
        },
        # Season 2024
        {
            "id": 1422119,
            "season": "2024",
            "city": "Mumbai",
            "date": "2024-04-11",
            "match_type": "League",
            "player_of_match": "JJ Bumrah",
            "venue": "Wankhede Stadium, Mumbai",
            "team1": "Mumbai Indians",
            "team2": "Royal Challengers Bengaluru",
            "toss_winner": "Mumbai Indians",
            "toss_decision": "field",
            "winner": "Mumbai Indians",
            "result": "wickets",
            "result_margin": 7,
        },
        {
            "id": 1422130,
            "season": "2024",
            "city": "Bengaluru",
            "date": "2024-04-28",
            "match_type": "League",
            "player_of_match": "V Kohli",
            "venue": "M Chinnaswamy Stadium, Bengaluru",
            "team1": "Gujarat Titans",
            "team2": "Royal Challengers Bengaluru",
            "toss_winner": "Royal Challengers Bengaluru",
            "toss_decision": "field",
            "winner": "Royal Challengers Bengaluru",
            "result": "wickets",
            "result_margin": 9,
        },
        {
            "id": 1422141,
            "season": "2024",
            "city": "Chennai",
            "date": "2024-05-05",
            "match_type": "League",
            "player_of_match": "MS Dhoni",
            "venue": "MA Chidambaram Stadium, Chennai",
            "team1": "Chennai Super Kings",
            "team2": "Kings XI Punjab",
            "toss_winner": "Kings XI Punjab",
            "toss_decision": "field",
            "winner": "Chennai Super Kings",
            "result": "runs",
            "result_margin": 24,
        },
    ]

    deliveries: list[dict[str, Any]] = []

    # --- Match 1304047 (2022): RCB vs MI ---
    # V Kohli: 64* off 46 (1 noball(1) + 45 balls(63), 1 wide)
    deliveries += _make_deliveries_for_batter(
        1304047, 1, "Royal Challengers Bangalore", "Mumbai Indians",
        "V Kohli", "F du Plessis", "JJ Bumrah", 1,
        _realistic_sequence(63, 45), not_out=True, include_wide=True, include_noball=True,
    )
    # F du Plessis: 40 off 30 (caught off JJ Bumrah)
    deliveries += _make_deliveries_for_batter(
        1304047, 1, "Royal Challengers Bangalore", "Mumbai Indians",
        "F du Plessis", "V Kohli", "JJ Bumrah", 9,
        _realistic_sequence(40, 30), not_out=False, dismissal_kind="caught", fielder="RG Sharma",
    )
    # RG Sharma: 52 off 36 (bowled by Mohammed Siraj)
    deliveries += _make_deliveries_for_batter(
        1304047, 2, "Mumbai Indians", "Royal Challengers Bangalore",
        "RG Sharma", "Ishan Kishan", "Mohammed Siraj", 1,
        _realistic_sequence(52, 36), not_out=False, dismissal_kind="bowled",
    )
    # Ishan Kishan: 30 off 22 (run out - bowler does NOT get wicket credit)
    deliveries += _make_deliveries_for_batter(
        1304047, 2, "Mumbai Indians", "Royal Challengers Bangalore",
        "Ishan Kishan", "RG Sharma", "Mohammed Siraj", 7,
        _realistic_sequence(30, 22), not_out=False, dismissal_kind="run out", fielder="V Kohli",
    )

    # --- Match 1304055 (2022): CSK vs GT ---
    # RD Gaikwad: 52 off 38 (ties RG Sharma at 52 runs in 2022!)
    deliveries += _make_deliveries_for_batter(
        1304055, 1, "Chennai Super Kings", "Gujarat Titans",
        "RD Gaikwad", "DP Conway", "Rashid Khan", 1,
        _realistic_sequence(52, 38), not_out=False, dismissal_kind="lbw",
    )
    # MS Dhoni: 42* off 24 (not out vs Rashid Khan)
    deliveries += _make_deliveries_for_batter(
        1304055, 1, "Chennai Super Kings", "Gujarat Titans",
        "MS Dhoni", "RA Jadeja", "Rashid Khan", 15,
        _realistic_sequence(42, 24), not_out=True,
    )
    # R Tewatia: 18* off 10 (all-not-out edge-case player)
    deliveries += _make_deliveries_for_batter(
        1304055, 2, "Gujarat Titans", "Chennai Super Kings",
        "R Tewatia", "HH Pandya", "RA Jadeja", 17,
        _realistic_sequence(18, 10), not_out=True,
    )
    # Shubman Gill: 48 off 35 (caught off RA Jadeja)
    deliveries += _make_deliveries_for_batter(
        1304055, 2, "Gujarat Titans", "Chennai Super Kings",
        "Shubman Gill", "R Tewatia", "RA Jadeja", 1,
        _realistic_sequence(48, 35), not_out=False, dismissal_kind="caught", fielder="MS Dhoni",
    )

    # --- Match 1304068 (2022): GT vs RCB ---
    # V Kohli: 36 off 27 (bowled by Rashid Khan) -> Kohli 2022 total = 100 runs
    deliveries += _make_deliveries_for_batter(
        1304068, 1, "Royal Challengers Bangalore", "Gujarat Titans",
        "V Kohli", "GJ Maxwell", "Rashid Khan", 3,
        _realistic_sequence(36, 27), not_out=False, dismissal_kind="bowled",
    )
    # Rashid Khan: 26* off 15 (not out vs Mohammed Siraj)
    deliveries += _make_deliveries_for_batter(
        1304068, 2, "Gujarat Titans", "Royal Challengers Bangalore",
        "Rashid Khan", "R Tewatia", "Mohammed Siraj", 15,
        _realistic_sequence(26, 15), not_out=True,
    )
    # KD Karthik: 0 legal balls faced, stumped off a wide!
    deliveries.append(
        {
            "match_id": 1304068,
            "inning": 1,
            "batting_team": "Royal Challengers Bangalore",
            "bowling_team": "Gujarat Titans",
            "over": 19,
            "ball": 6,
            "batter": "KD Karthik",
            "bowler": "Rashid Khan",
            "non_striker": "GJ Maxwell",
            "batsman_runs": 0,
            "extra_runs": 1,
            "total_runs": 1,
            "extras_type": "wides",
            "is_wicket": 1,
            "player_dismissed": "KD Karthik",
            "dismissal_kind": "stumped",
            "fielder": "WP Saha",
            "is_super_over": 0,
        }
    )

    # --- Match 1359475 (2023): RCB vs MI ---
    # RG Sharma: 68 off 44 (caught off Mohammed Siraj)
    deliveries += _make_deliveries_for_batter(
        1359475, 1, "Mumbai Indians", "Royal Challengers Bengaluru",
        "RG Sharma", "SA Yadav", "Mohammed Siraj", 1,
        _realistic_sequence(68, 44), not_out=False, dismissal_kind="caught", fielder="V Kohli",
    )
    # V Kohli: 82* off 54 (not out vs JJ Bumrah, includes 1 bye)
    deliveries += _make_deliveries_for_batter(
        1359475, 2, "Royal Challengers Bengaluru", "Mumbai Indians",
        "V Kohli", "F du Plessis", "JJ Bumrah", 1,
        _realistic_sequence(82, 53), not_out=True, include_bye=True,
    )

    # --- Match 1359486 (2023): CSK vs MI ---
    # RD Gaikwad: 22 off 18 (bowled by JJ Bumrah)
    deliveries += _make_deliveries_for_batter(
        1359486, 1, "Chennai Super Kings", "Mumbai Indians",
        "RD Gaikwad", "DP Conway", "JJ Bumrah", 1,
        _realistic_sequence(22, 18), not_out=False, dismissal_kind="bowled",
    )
    # RA Jadeja: 17 off 13 (caught off JJ Bumrah)
    deliveries += _make_deliveries_for_batter(
        1359486, 1, "Chennai Super Kings", "Mumbai Indians",
        "RA Jadeja", "MS Dhoni", "JJ Bumrah", 12,
        _realistic_sequence(17, 13), not_out=False, dismissal_kind="caught", fielder="SA Yadav",
    )
    # MS Dhoni: 34* off 18 (not out vs JJ Bumrah)
    deliveries += _make_deliveries_for_batter(
        1359486, 1, "Chennai Super Kings", "Mumbai Indians",
        "MS Dhoni", "S Dube", "JJ Bumrah", 16,
        _realistic_sequence(34, 18), not_out=True,
    )
    # RG Sharma: 50 off 36 (caught off RA Jadeja)
    deliveries += _make_deliveries_for_batter(
        1359486, 2, "Mumbai Indians", "Chennai Super Kings",
        "RG Sharma", "Ishan Kishan", "RA Jadeja", 1,
        _realistic_sequence(50, 36), not_out=False, dismissal_kind="caught", fielder="MS Dhoni",
    )

    # --- Match 1359501 (2023): GT vs DC ---
    # DA Warner: 21 off 16 (lbw Rashid Khan)
    deliveries += _make_deliveries_for_batter(
        1359501, 1, "Delhi Daredevils", "Gujarat Titans",
        "DA Warner", "PP Shaw", "Rashid Khan", 2,
        _realistic_sequence(21, 16), not_out=False, dismissal_kind="lbw",
    )
    # RR Pant: 22 off 15 (bowled Rashid Khan) -> Rashid Khan 2 wickets in 2023 (ties JJ Bumrah!)
    deliveries += _make_deliveries_for_batter(
        1359501, 1, "Delhi Daredevils", "Gujarat Titans",
        "RR Pant", "AR Patel", "Rashid Khan", 9,
        _realistic_sequence(22, 15), not_out=False, dismissal_kind="bowled",
    )
    # Shubman Gill: 82 off 50 (ties V Kohli at 82 runs in 2023!)
    deliveries += _make_deliveries_for_batter(
        1359501, 2, "Gujarat Titans", "Delhi Daredevils",
        "Shubman Gill", "B Sai Sudharsan", "Kuldeep Yadav", 1,
        _realistic_sequence(82, 50), not_out=False, dismissal_kind="caught", fielder="DA Warner",
    )

    # --- Match 1422119 (2024): MI vs RCB ---
    # V Kohli: 54 off 38 (caught JJ Bumrah)
    deliveries += _make_deliveries_for_batter(
        1422119, 1, "Royal Challengers Bengaluru", "Mumbai Indians",
        "V Kohli", "F du Plessis", "JJ Bumrah", 1,
        _realistic_sequence(54, 38), not_out=False, dismissal_kind="caught", fielder="Ishan Kishan",
    )
    # F du Plessis: 13 off 10 (bowled JJ Bumrah)
    deliveries += _make_deliveries_for_batter(
        1422119, 1, "Royal Challengers Bengaluru", "Mumbai Indians",
        "F du Plessis", "RM Patidar", "JJ Bumrah", 8,
        _realistic_sequence(13, 10), not_out=False, dismissal_kind="bowled",
    )
    # GJ Maxwell: 4 off 6 (lbw JJ Bumrah)
    deliveries += _make_deliveries_for_batter(
        1422119, 1, "Royal Challengers Bengaluru", "Mumbai Indians",
        "GJ Maxwell", "RM Patidar", "JJ Bumrah", 12,
        _realistic_sequence(4, 6), not_out=False, dismissal_kind="lbw",
    )
    # RG Sharma: 44* off 28 (not out vs Mohammed Siraj)
    deliveries += _make_deliveries_for_batter(
        1422119, 2, "Mumbai Indians", "Royal Challengers Bengaluru",
        "RG Sharma", "SA Yadav", "Mohammed Siraj", 1,
        _realistic_sequence(44, 28), not_out=True,
    )

    # --- Match 1422130 (2024): GT vs RCB ---
    # Rashid Khan: 24 off 14 (caught Mohammed Siraj)
    deliveries += _make_deliveries_for_batter(
        1422130, 1, "Gujarat Titans", "Royal Challengers Bengaluru",
        "Rashid Khan", "R Tewatia", "Mohammed Siraj", 17,
        _realistic_sequence(24, 14), not_out=False, dismissal_kind="caught", fielder="V Kohli",
    )
    # F du Plessis: 14 off 10 (bowled Rashid Khan)
    deliveries += _make_deliveries_for_batter(
        1422130, 2, "Royal Challengers Bengaluru", "Gujarat Titans",
        "F du Plessis", "V Kohli", "Rashid Khan", 1,
        _realistic_sequence(14, 10), not_out=False, dismissal_kind="bowled",
    )
    # V Kohli: 102* off 60 (century! not out vs Rashid Khan)
    deliveries += _make_deliveries_for_batter(
        1422130, 2, "Royal Challengers Bengaluru", "Gujarat Titans",
        "V Kohli", "RM Patidar", "Rashid Khan", 3,
        _realistic_sequence(102, 60), not_out=True,
    )

    # --- Match 1422141 (2024): CSK vs PBKS ---
    # MS Dhoni: 28 off 16 (caught Arshdeep Singh)
    deliveries += _make_deliveries_for_batter(
        1422141, 1, "Chennai Super Kings", "Kings XI Punjab",
        "MS Dhoni", "RA Jadeja", "Arshdeep Singh", 18,
        _realistic_sequence(28, 16), not_out=False, dismissal_kind="caught", fielder="S Dhawan",
    )

    # --- Super Over delivery (must be excluded from regular career/season stats) ---
    deliveries.append(
        {
            "match_id": 1304047,
            "inning": 3,
            "batting_team": "Royal Challengers Bangalore",
            "bowling_team": "Mumbai Indians",
            "over": 1,
            "ball": 1,
            "batter": "V Kohli",
            "bowler": "JJ Bumrah",
            "non_striker": "F du Plessis",
            "batsman_runs": 6,
            "extra_runs": 0,
            "total_runs": 6,
            "extras_type": None,
            "is_wicket": 0,
            "player_dismissed": None,
            "dismissal_kind": None,
            "fielder": None,
            "is_super_over": 1,
        }
    )

    # --- Deliberate Data-Quality Anomalies ---
    # 1) Exact duplicate delivery row
    deliveries.append(dict(deliveries[0]))

    # 2) Corrupt negative batsman_runs row
    deliveries.append(
        {
            "match_id": 1304047,
            "inning": 1,
            "batting_team": "Royal Challengers Bangalore",
            "bowling_team": "Mumbai Indians",
            "over": 10,
            "ball": 3,
            "batter": "V Kohli",
            "bowler": "JJ Bumrah",
            "non_striker": "F du Plessis",
            "batsman_runs": -4,
            "extra_runs": 0,
            "total_runs": -4,
            "extras_type": None,
            "is_wicket": 0,
            "player_dismissed": None,
            "dismissal_kind": None,
            "fielder": None,
            "is_super_over": 0,
        }
    )

    # 3) Missing ball & over & batsman_runs row (missing balls data test case)
    deliveries.append(
        {
            "match_id": 1359475,
            "inning": 2,
            "batting_team": "Royal Challengers Bengaluru",
            "bowling_team": "Mumbai Indians",
            "over": None,
            "ball": None,
            "batter": "V Kohli",
            "bowler": "JJ Bumrah",
            "non_striker": "F du Plessis",
            "batsman_runs": None,
            "extra_runs": None,
            "total_runs": None,
            "extras_type": None,
            "is_wicket": 0,
            "player_dismissed": None,
            "dismissal_kind": None,
            "fielder": None,
            "is_super_over": 0,
        }
    )

    matches_df = pd.DataFrame(matches)
    deliveries_df = pd.DataFrame(deliveries)

    matches_path = raw_dir / "matches.csv"
    deliveries_path = raw_dir / "deliveries.csv"
    matches_df.to_csv(matches_path, index=False)
    deliveries_df.to_csv(deliveries_path, index=False)
    return matches_path, deliveries_path


if __name__ == "__main__":
    m_path, d_path = generate_sample_ipl_dataset()
    print(f"Generated sample matches: {m_path}")
    print(f"Generated sample deliveries: {d_path}")

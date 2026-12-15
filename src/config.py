"""Central configuration and cricket rule constants for the IPL Player Performance project."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DATA_REFERENCE_DIR = PROJECT_ROOT / "data" / "reference"
OUTPUT_DIR = PROJECT_ROOT / "output"
SQL_ORACLE_DIR = PROJECT_ROOT / "sql" / "oracle"

# Canonical franchise name normalization map (handles historical IPL renames)
TEAM_NAME_MAP = {
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
    "Pune Warriors": "Pune Warriors India",
    "Deccan Chargers": "Deccan Chargers",
    "Gujarat Lions": "Gujarat Lions",
    "Kochi Tuskers Kerala": "Kochi Tuskers Kerala",
}

# Dismissal kinds NOT credited to the bowler
NON_BOWLER_DISMISSALS = {
    "run out",
    "retired hurt",
    "retired out",
    "obstructing the field",
    "hit the ball twice",
    "timed out",
}

# Dismissal kinds that do NOT count as a batting dismissal
NON_BATTER_OUT_DISMISSALS = {
    "retired hurt",
}

# Featured 5 players for official stats verification
FEATURED_PLAYERS = [
    "V Kohli",
    "RG Sharma",
    "MS Dhoni",
    "JJ Bumrah",
    "Rashid Khan",
]

# Required columns across supported Kaggle IPL dataset versions
RAW_MATCH_ALIASES = {
    "id": ["id", "match_id"],
    "season": ["season", "year"],
    "city": ["city"],
    "date": ["date", "match_date"],
    "match_type": ["match_type", "stage"],
    "player_of_match": ["player_of_match"],
    "venue": ["venue"],
    "team1": ["team1"],
    "team2": ["team2"],
    "toss_winner": ["toss_winner"],
    "toss_decision": ["toss_decision"],
    "winner": ["winner"],
    "result": ["result"],
    "result_margin": ["result_margin"],
}

RAW_DELIVERY_ALIASES = {
    "match_id": ["match_id", "id"],
    "inning": ["inning", "innings"],
    "batting_team": ["batting_team"],
    "bowling_team": ["bowling_team"],
    "over": ["over"],
    "ball": ["ball"],
    "batter": ["batter", "batsman"],
    "bowler": ["bowler"],
    "non_striker": ["non_striker"],
    "batsman_runs": ["batsman_runs", "batter_runs"],
    "extra_runs": ["extra_runs"],
    "total_runs": ["total_runs"],
    "extras_type": ["extras_type", "extra_type"],
    "is_wicket": ["is_wicket"],
    "player_dismissed": ["player_dismissed"],
    "dismissal_kind": ["dismissal_kind"],
    "fielder": ["fielder"],
    "is_super_over": ["is_super_over"],
}

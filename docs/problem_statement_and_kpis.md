# Problem Statement and KPI Definitions

## 1. Problem Statement
Franchise analysts, coaches, and broadcasters rely on ball-by-ball Indian Premier League (IPL) match logs to evaluate player consistency, scoring tempo, wicket-taking impact, and season-over-season trends. Raw ball-by-ball CSV exports (such as Kaggle's `matches.csv` and `deliveries.csv`) contain mixed date formats, historical franchise renames, duplicate entries, missing ball metadata, super-over deliveries, and cricket-specific scoring subtleties (wides, no-balls, byes, run-outs, and not-out innings).

This project implements a reproducible **Python ETL -> Oracle SQL Star Schema -> Interactive Dashboard / Power BI** pipeline that cleans raw ball-by-ball logs, models cricket rules accurately, reconciles player totals across Python and SQL against official benchmark expectations, and surfaces Player Cards, Season Leaderboards, and Head-to-Head Player Comparisons.

## 2. Cricket-Accurate KPI Definitions

### Batting KPIs (Regular Overs Only: `is_super_over = 0`)
| KPI | Formula / Rule | Edge-Case Handling |
|---|---|---|
| **Innings (Batted)** | Distinct `match_id` where player appeared as `batter` or `player_dismissed` | Excludes Super Overs (`is_super_over = 1`) |
| **Dismissals (Outs)** | Count of deliveries where `player_dismissed = player` and `is_wicket = 1` | Excludes `retired hurt` (counts as Not Out) |
| **Not Outs (NO)** | `Innings - Dismissals` | Clamped at `>= 0` |
| **Runs** | `SUM(batsman_runs)` | Excludes extras and negative corrupt rows |
| **Balls Faced (BF)** | Count of deliveries where `extras_type != 'wides'` | No-balls **count** as balls faced; wides do **not** |
| **Batting Average** | `Runs / Dismissals` | Returns `NULL` / `N/A` when `Dismissals = 0` (all not-out innings) |
| **Strike Rate (SR)** | `(Runs / Balls Faced) * 100` | Returns `NULL` / `N/A` when `Balls Faced = 0` (e.g., stumped off wide) |
| **Highest Score (HS)** | Max match-level `SUM(batsman_runs)` | Appends `*` if player was Not Out in that match |
| **50s / 100s** | Count of match innings with `50 <= Runs <= 99` / `Runs >= 100` | Computed per `(match_id, batter)` |

### Bowling KPIs (Regular Overs Only: `is_super_over = 0`)
| KPI | Formula / Rule | Edge-Case Handling |
|---|---|---|
| **Legal Balls Bowled** | Count of deliveries where `extras_type NOT IN ('wides', 'noballs')` | Byes/legbyes count as legal balls bowled |
| **Overs** | `FLOOR(Legal Balls / 6) + (Legal Balls MOD 6) / 10` | Display format (e.g., `38.4` = 38 overs, 4 balls) |
| **Runs Conceded** | `SUM(batsman_runs + extra_runs)` excluding `byes`, `legbyes`, `penalty` | Official cricket rule: byes/legbyes not charged to bowler |
| **Wickets** | Count of `is_wicket = 1` excluding `run out`, `retired hurt`, `retired out`, `obstructing the field` | Run-outs are never credited to the bowler |
| **Economy Rate** | `Runs Conceded / (Legal Balls / 6.0)` | Returns `NULL` when `Legal Balls = 0` |
| **Bowling Average** | `Runs Conceded / Wickets` | Returns `NULL` when `Wickets = 0` |
| **Bowling Strike Rate** | `Legal Balls / Wickets` | Returns `NULL` when `Wickets = 0` |

### Ranking & Tie Handling
- **`RANK()` (`rank_min`)**: `1, 1, 3` — tied players receive the same rank, next rank skips (`3`).
- **`DENSE_RANK()` (`dense_rank`)**: `1, 1, 2` — tied players receive the same rank, next rank does not skip (`2`).

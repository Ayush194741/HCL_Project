# Power BI Desktop Build Guide (Question 21)

> **Note:** `.pbix` is a proprietary Microsoft Power BI Desktop binary package that must be saved inside Power BI Desktop on Windows. All star-schema data tables, Oracle views, DAX measures (`dax_measures.dax`), and visual theme (`theme.json`) are pre-built here so you can assemble and save `ipl_player_performance.pbix` in under 10 minutes.

## 1. Connect Data Source
Choose either:
- **Option A (CSV Import — Fastest):** Power BI Desktop -> *Get Data -> Text/CSV* -> import from `data/processed/`:
  - `dim_season.csv`
  - `dim_team.csv`
  - `dim_player.csv`
  - `dim_match.csv`
  - `fact_delivery.csv`
  - `player_cards.csv` (pre-aggregated summary for instant Player Cards)
  - `batting_season.csv` & `bowling_season.csv`
- **Option B (Oracle Database):** *Get Data -> Oracle database* -> connect to your Oracle instance after running `sql/oracle/01_ddl.sql` through `03_views.sql` and import `DIM_*`, `FACT_DELIVERY`, and `VW_*` views.

## 2. Configure Star-Schema Relationships
- `dim_season[season]` (1) -> (*) `dim_match[season]`
- `dim_season[season]` (1) -> (*) `fact_delivery[season]`
- `dim_match[match_id]` (1) -> (*) `fact_delivery[match_id]`
- `dim_player[player_name]` (1) -> (*) `fact_delivery[batter]` (Active)
- `dim_player[player_name]` (1) -> (*) `fact_delivery[bowler]` (Inactive; activate via `USERELATIONSHIP` when needed, or use `player_cards.csv` / `bowling_season.csv` directly)

## 3. Apply Theme & Create DAX Measures
1. *View -> Themes -> Browse for themes* -> select `powerbi/theme.json`.
2. Create a `_Measures` table and paste the formulas from `powerbi/dax_measures.dax`.

## 4. Required Report Pages (Matches Acceptance Criteria)
1. **Page 1 — Player Cards & Overview**
   - Slicers: `dim_season[season]`, `dim_team[team_name]`, `dim_player[player_name]`
   - Multi-row / New Card Visuals: Runs, Batting Average, Strike Rate, Not Outs, Highest Score, Wickets, Economy Rate
   - Bar Chart: Top 10 Batters by Runs + Top 10 Bowlers by Wickets
   - Drill-through / Drill-down table: `batter_vs_bowler.csv`
2. **Page 2 — Top Performers by Season**
   - Matrix / Clustered Bar Chart: `batting_season[season]` + `player_name` sorted by `rank_min` (Orange Cap) and `bowling_season` (Purple Cap)
   - Display both `rank_min` (`RANK`) and `dense_rank` (`DENSE_RANK`) to highlight tie handling
3. **Page 3 — Player Comparison Page**
   - Duplicate `dim_player` as disconnected table `Player B`
   - Two Single-Select Slicers (`Player A` vs `Player B`)
   - Side-by-side KPI cards + Season Runs Line Chart + Radar/Clustered Column Chart comparing Runs, Average, Strike Rate, Wickets, and Economy.

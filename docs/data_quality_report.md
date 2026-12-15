# Data-Quality & Reconciliation Report

## 1. Ingestion & Cleaning Audit
Run `python run_pipeline.py` to regenerate `output/data_quality_report.json` and `output/verification_report.json` for any dataset (sample or full Kaggle CSVs).

### Sample Dataset Audit Summary
| Metric | Count | Action Taken |
|---|---:|---|
| Raw `matches.csv` rows | 9 | Validated schema, parsed mixed dates (`YYYY-MM-DD` & `DD/MM/YYYY`) |
| Raw `deliveries.csv` rows | 735 | Checked for duplicates, nulls, negative values, and orphans |
| Legacy franchise names normalized | 5 | Mapped `Royal Challengers Bangalore`, `Delhi Daredevils`, `Kings XI Punjab` to canonical names |
| Exact duplicate deliveries removed | 1 | Dropped exact duplicate while keeping valid re-bowled wides/no-balls |
| Missing ball/over/runs rows quarantined | 1 | Isolated to `data/processed/quarantined_deliveries.csv` |
| Negative runs rows quarantined | 1 | Isolated to `data/processed/quarantined_deliveries.csv` |
| Super Over deliveries flagged | 1 | Flagged `is_super_over = 1` and excluded from regular career/season stats |
| Clean `fact_delivery.csv` rows | 732 | Loaded to star schema |

## 2. Key Test Cases Verified
1. **Not-Out Innings & Zero Dismissals**:
   - `MS Dhoni`: 3 innings, 2 not outs, 1 dismissal, 104 runs -> Batting Average = `104.00` (not `104 / 3`).
   - `R Tewatia`: 1 innings, 1 not out, 0 dismissals, 18 runs -> Batting Average = `NULL` (`NaN`), Strike Rate = `180.00`.
2. **Ties in Rank (`RANK` vs `DENSE_RANK`)**:
   - **Season 2023 Batting**: `Shubman Gill` and `V Kohli` tie at `82` runs -> both receive `rank_min = 2` and `dense_rank = 2`; next rank (`MS Dhoni`, `34` runs) receives `rank_min = 4` and `dense_rank = 3`.
   - **Career Bowling**: `JJ Bumrah` and `Rashid Khan` tie at `6` wickets -> both receive `rank_min = 1` and `dense_rank = 1`; `Mohammed Siraj` (`3` wickets) receives `rank_min = 3` and `dense_rank = 2`.
3. **Missing Balls Data & Zero Legal Balls Faced**:
   - Raw delivery row with null `over`, `ball`, and `batsman_runs` is quarantined before analytics.
   - `KD Karthik` (stumped off a wide) has `balls_faced = 0` and `dismissals = 1` -> Strike Rate safely resolves to `NULL` (`NaN`) without division-by-zero errors.

## 3. Five-Player Cross-Tool Reconciliation
All 5 featured players match 100% across **Python Pandas**, **SQLite/Oracle-equivalent SQL queries**, and `data/reference/official_stats_sample_expected.json`:
- **V Kohli**: 338 runs, Avg `169.00`, SR `150.22`, HS `102*`
- **RG Sharma**: 214 runs, Avg `71.33`, SR `148.61`, HS `68`
- **MS Dhoni**: 104 runs, Avg `104.00`, SR `179.31`, HS `42*`
- **JJ Bumrah**: 6 wickets, Econ `8.59`, Bowl Avg `55.33`, BBI `3/71`
- **Rashid Khan**: 6 wickets, Econ `9.16`, Bowl Avg `48.33`, BBI `2/37` (plus 50 runs @ SR `172.41`)

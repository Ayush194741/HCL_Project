-- =============================================================================
-- Question 21: IPL Player Performance Dashboard
-- Script: 02_load.sql (Oracle Database)
-- Purpose: Load cleaned star-schema CSVs produced by src/clean_ipl_data.py
--          via Oracle Directory + External Tables (or SQL*Loader .ctl files)
-- =============================================================================

-- Option A: Create an Oracle Directory pointing to data/processed/
-- (Run as DBA or user with CREATE ANY DIRECTORY privilege)
-- CREATE OR REPLACE DIRECTORY IPL_DATA_DIR AS '/path/to/ipl-player-performance-dashboard/data/processed';
-- GRANT READ, WRITE ON DIRECTORY IPL_DATA_DIR TO ipl_user;

-- Option B: Use SQL*Loader from shell after running python src/clean_ipl_data.py:
--   sqlldr userid=ipl_user/password@orcl control=sql/oracle/ctl/dim_season.ctl
--   sqlldr userid=ipl_user/password@orcl control=sql/oracle/ctl/dim_team.ctl
--   sqlldr userid=ipl_user/password@orcl control=sql/oracle/ctl/dim_player.ctl
--   sqlldr userid=ipl_user/password@orcl control=sql/oracle/ctl/dim_match.ctl
--   sqlldr userid=ipl_user/password@orcl control=sql/oracle/ctl/fact_delivery.ctl

-- Post-load data reconciliation checks (run in SQL*Plus / SQL Developer):
SELECT 'DIM_SEASON' AS table_name, COUNT(*) AS row_count FROM DIM_SEASON
UNION ALL
SELECT 'DIM_TEAM', COUNT(*) FROM DIM_TEAM
UNION ALL
SELECT 'DIM_PLAYER', COUNT(*) FROM DIM_PLAYER
UNION ALL
SELECT 'DIM_MATCH', COUNT(*) FROM DIM_MATCH
UNION ALL
SELECT 'FACT_DELIVERY', COUNT(*) FROM FACT_DELIVERY;

-- Verify total regular-over runs match Python data_quality_report.json
SELECT
    COUNT(*) AS regular_deliveries,
    SUM(TOTAL_RUNS) AS total_clean_runs_excl_super_over
FROM FACT_DELIVERY
WHERE IS_SUPER_OVER = 0;

-- Verify no negative runs or super-over contamination in views
SELECT COUNT(*) AS invalid_run_rows
FROM FACT_DELIVERY
WHERE BATSMAN_RUNS < 0 OR TOTAL_RUNS < 0;

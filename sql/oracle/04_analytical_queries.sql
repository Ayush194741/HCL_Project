-- =============================================================================
-- Question 21: IPL Player Performance Dashboard
-- Script: 04_analytical_queries.sql (Oracle Database)
-- Purpose: Verification queries, season leaderboards, edge-case checks, player comparison
-- =============================================================================

-- 1. Verify 5 Featured Players (Runs, Average, Strike Rate, Wickets, Economy)
SELECT
    PLAYER_NAME,
    PRIMARY_TEAM,
    PLAYER_ROLE,
    BATTING_INNINGS,
    NOT_OUTS,
    RUNS,
    BALLS_FACED,
    BATTING_AVERAGE,
    STRIKE_RATE,
    WICKETS,
    ECONOMY_RATE,
    BOWLING_AVERAGE
FROM VW_PLAYER_CARD_SUMMARY
WHERE PLAYER_NAME IN ('V Kohli', 'RG Sharma', 'MS Dhoni', 'JJ Bumrah', 'Rashid Khan')
ORDER BY NVL(RUNS, 0) DESC, NVL(WICKETS, 0) DESC;

-- 2. Top Performers by Season (Batting - Orange Cap Leaderboard with Ties)
SELECT
    SEASON,
    SEASON_RANK,
    SEASON_DENSE_RANK,
    PLAYER_NAME,
    PRIMARY_TEAM,
    INNINGS,
    NOT_OUTS,
    RUNS,
    BALLS_FACED,
    BATTING_AVERAGE,
    STRIKE_RATE
FROM VW_BATTING_SEASON_RANKED
WHERE SEASON_RANK <= 5
ORDER BY SEASON, SEASON_RANK, STRIKE_RATE DESC;

-- 3. Top Performers by Season (Bowling - Purple Cap Leaderboard with Ties)
SELECT
    SEASON,
    SEASON_RANK,
    SEASON_DENSE_RANK,
    PLAYER_NAME,
    PRIMARY_TEAM,
    INNINGS,
    OVERS,
    RUNS_CONCEDED,
    WICKETS,
    ECONOMY_RATE,
    BOWLING_AVERAGE
FROM VW_BOWLING_SEASON_RANKED
WHERE SEASON_RANK <= 5
ORDER BY SEASON, SEASON_RANK, ECONOMY_RATE ASC;

-- 4. Key Test Case A: Not-Out Innings & All-Not-Out Players (NULL Average check)
SELECT
    PLAYER_NAME,
    INNINGS,
    DISMISSALS,
    NOT_OUTS,
    RUNS,
    BATTING_AVERAGE,
    STRIKE_RATE
FROM VW_BATTING_CAREER_RANKED
WHERE NOT_OUTS > 0
ORDER BY NOT_OUTS DESC, RUNS DESC;

-- 5. Key Test Case B: Ties in Rank (Compare RANK vs DENSE_RANK)
SELECT
    SEASON,
    PLAYER_NAME,
    RUNS,
    SEASON_RANK,
    SEASON_DENSE_RANK
FROM VW_BATTING_SEASON_RANKED
WHERE (SEASON, RUNS) IN (
    SELECT SEASON, RUNS
    FROM VW_BATTING_SEASON_RANKED
    GROUP BY SEASON, RUNS
    HAVING COUNT(*) > 1
)
ORDER BY SEASON, SEASON_RANK, PLAYER_NAME;

-- 6. Key Test Case C: Zero Legal Balls Faced (NULL Strike Rate without divide-by-zero)
SELECT
    PLAYER_NAME,
    INNINGS,
    DISMISSALS,
    RUNS,
    BALLS_FACED,
    BATTING_AVERAGE,
    STRIKE_RATE
FROM VW_BATTING_CAREER_RANKED
WHERE BALLS_FACED = 0;

-- 7. Player Comparison Query (e.g. V Kohli vs RG Sharma across seasons)
SELECT
    SEASON,
    PLAYER_NAME,
    INNINGS,
    NOT_OUTS,
    RUNS,
    BALLS_FACED,
    BATTING_AVERAGE,
    STRIKE_RATE,
    SEASON_RANK
FROM VW_BATTING_SEASON_RANKED
WHERE PLAYER_NAME IN ('V Kohli', 'RG Sharma')
ORDER BY SEASON, PLAYER_NAME;

-- 8. Batter vs Bowler Head-to-Head Matchup Drill-Down
SELECT
    BATTER,
    BOWLER,
    SUM(IS_LEGAL_BATTER_BALL) AS BALLS_FACED,
    SUM(BATSMAN_RUNS) AS RUNS_SCORED,
    SUM(
        CASE
            WHEN IS_WICKET = 1
             AND LOWER(NVL(DISMISSAL_KIND, 'none')) NOT IN (
                'run out', 'retired hurt', 'retired out',
                'obstructing the field', 'hit the ball twice', 'timed out'
             )
            THEN 1 ELSE 0
        END
    ) AS DISMISSALS,
    ROUND((SUM(BATSMAN_RUNS) / NULLIF(SUM(IS_LEGAL_BATTER_BALL), 0)) * 100, 2) AS STRIKE_RATE
FROM FACT_DELIVERY
WHERE IS_SUPER_OVER = 0
GROUP BY BATTER, BOWLER
HAVING SUM(IS_LEGAL_BATTER_BALL) >= 10
ORDER BY RUNS_SCORED DESC, BALLS_FACED DESC;

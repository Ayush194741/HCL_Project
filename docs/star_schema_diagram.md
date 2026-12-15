# Star-Schema Architecture & ER Diagram

## 1. Dimensional Model Overview
The data warehouse uses a **Star Schema** centered on `FACT_DELIVERY` (grain: **one delivery / ball bowled in an IPL match**), linked to four conformed dimension tables (`DIM_SEASON`, `DIM_TEAM`, `DIM_PLAYER`, `DIM_MATCH`) and exposed via five analytical Oracle SQL views (`VW_BATTING_CAREER_RANKED`, `VW_BATTING_SEASON_RANKED`, `VW_BOWLING_CAREER_RANKED`, `VW_BOWLING_SEASON_RANKED`, `VW_PLAYER_CARD_SUMMARY`).

## 2. Mermaid Entity-Relationship Diagram

```mermaid
erDiagram
    DIM_SEASON ||--o{ DIM_MATCH : "contains"
    DIM_SEASON ||--o{ FACT_DELIVERY : "partitions"
    DIM_MATCH ||--o{ FACT_DELIVERY : "logs_deliveries"
    DIM_PLAYER ||--o{ FACT_DELIVERY : "bats_or_bowls"
    DIM_TEAM ||--o{ DIM_MATCH : "plays_in"

    DIM_SEASON {
        NUMBER(4) SEASON PK
    }

    DIM_TEAM {
        NUMBER(10) TEAM_ID PK
        VARCHAR2(100) TEAM_NAME UK
    }

    DIM_PLAYER {
        NUMBER(10) PLAYER_ID PK
        VARCHAR2(120) PLAYER_NAME UK
        VARCHAR2(100) PRIMARY_TEAM
    }

    DIM_MATCH {
        NUMBER(12) MATCH_ID PK
        NUMBER(4) SEASON FK
        DATE MATCH_DATE
        VARCHAR2(80) CITY
        VARCHAR2(200) VENUE
        VARCHAR2(100) TEAM1
        VARCHAR2(100) TEAM2
        VARCHAR2(100) WINNER
        VARCHAR2(120) PLAYER_OF_MATCH
    }

    FACT_DELIVERY {
        NUMBER(14) DELIVERY_ID PK
        NUMBER(12) MATCH_ID FK
        NUMBER(4) SEASON FK
        NUMBER(2) INNING
        NUMBER(3) OVER_NUM
        NUMBER(3) BALL_NUM
        VARCHAR2(100) BATTING_TEAM
        VARCHAR2(100) BOWLING_TEAM
        VARCHAR2(120) BATTER
        VARCHAR2(120) BOWLER
        NUMBER(2) BATSMAN_RUNS
        NUMBER(2) EXTRA_RUNS
        NUMBER(2) TOTAL_RUNS
        VARCHAR2(20) EXTRAS_TYPE
        NUMBER(1) IS_WICKET
        VARCHAR2(120) PLAYER_DISMISSED
        VARCHAR2(40) DISMISSAL_KIND
        NUMBER(1) IS_SUPER_OVER
        NUMBER(1) IS_LEGAL_BATTER_BALL
        NUMBER(1) IS_LEGAL_BOWLER_BALL
        NUMBER(2) BOWLER_RUNS_CONCEDED
    }
```

## 3. Design Decisions
1. **Pre-computed Cricket Flags on `FACT_DELIVERY`**: Storing `IS_LEGAL_BATTER_BALL`, `IS_LEGAL_BOWLER_BALL`, and `BOWLER_RUNS_CONCEDED` during ETL guarantees identical, fast aggregations across Oracle SQL, SQLite verification, Python Pandas, and Power BI DAX.
2. **Franchise Normalization**: Historical renames (`Royal Challengers Bangalore` -> `Royal Challengers Bengaluru`, `Delhi Daredevils` -> `Delhi Capitals`, `Kings XI Punjab` -> `Punjab Kings`) are unified at ETL load so team slicers aggregate franchise history cleanly.

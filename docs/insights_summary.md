# Insights Summary — IPL Player Performance Dashboard

1. **Not-Out Context Transforms Batting Average**: Finishers like `MS Dhoni` (`104.00` avg, `179.31` SR across 3 innings with 2 not-outs) and `R Tewatia` (`18*` with 0 dismissals) demonstrate why raw `runs / innings` severely understates finisher value compared to official `runs / dismissals`.
2. **Scoring Tempo vs. Volume Separation**: Across the sample seasons, `V Kohli` leads total run volume (`338` runs, including `102*` in 2024 at `150.22` SR), while `MS Dhoni` (`179.31` SR) and `Rashid Khan` (`172.41` SR) deliver peak late-overs acceleration.
3. **Extras & Dismissal Attribution Matter for Bowlers**: Excluding `byes` from bowler runs conceded and excluding `run out` dismissals from bowler wicket counts prevents artificial inflation of bowler economy and wicket tallies.
4. **Tie-Aware Season Leaderboards**: Using both `RANK()` and `DENSE_RANK()` highlights shared season peaks (such as the 2023 82-run tie between `Shubman Gill` and `V Kohli` and the 6-wicket career tie between `JJ Bumrah` and `Rashid Khan`) without misordering subsequent performers.
5. **All-Rounder Dual Impact**: `Rashid Khan` stands out in the unified `VW_PLAYER_CARD_SUMMARY` view by ranking #1 (tied) in career wickets (`6`) while simultaneously maintaining a `172.41` batting strike rate.

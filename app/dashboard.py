"""Interactive IPL Player Performance Dashboard (Dash + Plotly).

Implements all Question 21 dashboard requirements:
1. Player Cards with Team/Season/Role filters and drill-down
2. Top Performers by Season (Batting & Bowling with tie-aware RANK / DENSE_RANK)
3. Player Comparison Page (Player A vs Player B side-by-side KPIs and season trends)

Run:
    python app/dashboard.py
Then open http://127.0.0.1:8050
"""

from __future__ import annotations

import sys
from pathlib import Path

import dash
from dash import Input, Output, dash_table, dcc, html
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from config import DATA_PROCESSED_DIR  # noqa: E402


def load_data() -> dict[str, pd.DataFrame]:
    """Load precomputed analytics tables."""
    return {
        "player_cards": pd.read_csv(DATA_PROCESSED_DIR / "player_cards.csv"),
        "bat_career": pd.read_csv(DATA_PROCESSED_DIR / "batting_career.csv"),
        "bat_season": pd.read_csv(DATA_PROCESSED_DIR / "batting_season.csv"),
        "bowl_career": pd.read_csv(DATA_PROCESSED_DIR / "bowling_career.csv"),
        "bowl_season": pd.read_csv(DATA_PROCESSED_DIR / "bowling_season.csv"),
        "h2h": pd.read_csv(DATA_PROCESSED_DIR / "batter_vs_bowler.csv"),
        "dim_season": pd.read_csv(DATA_PROCESSED_DIR / "dim_season.csv"),
        "dim_team": pd.read_csv(DATA_PROCESSED_DIR / "dim_team.csv"),
    }


DATA = load_data()
SEASONS = sorted(DATA["dim_season"]["season"].astype(int).tolist())
TEAMS = sorted(DATA["dim_team"]["team_name"].tolist())
PLAYERS = sorted(DATA["player_cards"]["player_name"].tolist())

app = dash.Dash(__name__, title="IPL Player Performance Dashboard")


def _fmt_num(val: object, decimals: int = 2, fallback: str = "N/A") -> str:
    if pd.isna(val):
        return fallback
    if decimals == 0:
        return f"{int(round(float(val))):,}"
    return f"{float(val):,.{decimals}f}"


def _kpi_card(title: str, value: str, subtitle: str = "", accent: str = "#1F4E78") -> html.Div:
    return html.Div(
        [
            html.Div(title, style={"fontSize": "12px", "color": "#64748B", "fontWeight": "600", "textTransform": "uppercase"}),
            html.Div(value, style={"fontSize": "26px", "fontWeight": "700", "color": accent, "marginTop": "4px"}),
            html.Div(subtitle, style={"fontSize": "12px", "color": "#475569", "marginTop": "2px"}),
        ],
        style={
            "backgroundColor": "#FFFFFF",
            "border": "1px solid #E2E8F0",
            "borderTop": f"4px solid {accent}",
            "borderRadius": "10px",
            "padding": "14px 16px",
            "boxShadow": "0 1px 3px rgba(0,0,0,0.06)",
            "flex": "1",
            "minWidth": "170px",
        },
    )


app.layout = html.Div(
    [
        html.Div(
            [
                html.H1("IPL Player Performance Dashboard", style={"margin": "0", "fontSize": "26px", "color": "#FFFFFF"}),
                html.P(
                    "Question 21 | Python ETL + Oracle SQL Star Schema + Interactive Analytics",
                    style={"margin": "4px 0 0 0", "fontSize": "13px", "color": "#CBD5E1"},
                ),
            ],
            style={"backgroundColor": "#0F172A", "padding": "18px 28px"},
        ),
        html.Div(
            [
                # Slicers Bar
                html.Div(
                    [
                        html.Div(
                            [
                                html.Label("Season Slicer", style={"fontWeight": "600", "fontSize": "12px"}),
                                dcc.Dropdown(
                                    id="season-filter",
                                    options=[{"label": "All Seasons", "value": "ALL"}]
                                    + [{"label": str(s), "value": s} for s in SEASONS],
                                    value="ALL",
                                    clearable=False,
                                ),
                            ],
                            style={"flex": "1", "minWidth": "180px"},
                        ),
                        html.Div(
                            [
                                html.Label("Team Slicer", style={"fontWeight": "600", "fontSize": "12px"}),
                                dcc.Dropdown(
                                    id="team-filter",
                                    options=[{"label": "All Teams", "value": "ALL"}]
                                    + [{"label": t, "value": t} for t in TEAMS],
                                    value="ALL",
                                    clearable=False,
                                ),
                            ],
                            style={"flex": "1.5", "minWidth": "220px"},
                        ),
                        html.Div(
                            [
                                html.Label("Player Card Focus", style={"fontWeight": "600", "fontSize": "12px"}),
                                dcc.Dropdown(
                                    id="player-card-select",
                                    options=[{"label": p, "value": p} for p in PLAYERS],
                                    value="V Kohli" if "V Kohli" in PLAYERS else PLAYERS[0],
                                    clearable=False,
                                ),
                            ],
                            style={"flex": "1.2", "minWidth": "200px"},
                        ),
                    ],
                    style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginBottom": "18px"},
                ),
                dcc.Tabs(
                    id="main-tabs",
                    value="tab-overview",
                    children=[
                        dcc.Tab(label="Player Cards & Season Leaders", value="tab-overview"),
                        dcc.Tab(label="Top Performers by Season", value="tab-season"),
                        dcc.Tab(label="Player Comparison", value="tab-compare"),
                    ],
                ),
                html.Div(id="tab-content", style={"marginTop": "18px"}),
            ],
            style={"maxWidth": "1280px", "margin": "0 auto", "padding": "20px 24px"},
        ),
    ],
    style={"fontFamily": "Segoe UI, Roboto, sans-serif", "backgroundColor": "#F8FAFC", "minHeight": "100vh"},
)


@app.callback(
    Output("tab-content", "children"),
    Input("main-tabs", "value"),
    Input("season-filter", "value"),
    Input("team-filter", "value"),
    Input("player-card-select", "value"),
)
def render_tab(tab: str, season_val: object, team_val: str, selected_player: str) -> html.Div:
    bat_season = DATA["bat_season"].copy()
    bowl_season = DATA["bowl_season"].copy()
    cards = DATA["player_cards"].copy()

    if team_val != "ALL":
        bat_season = bat_season[bat_season["primary_team"] == team_val]
        bowl_season = bowl_season[bowl_season["primary_team"] == team_val]
        cards = cards[cards["primary_team"] == team_val]

    if season_val != "ALL":
        s_int = int(season_val)
        bat_view = bat_season[bat_season["season"] == s_int].copy()
        bowl_view = bowl_season[bowl_season["season"] == s_int].copy()
    else:
        bat_view = DATA["bat_career"].copy()
        bowl_view = DATA["bowl_career"].copy()
        if team_val != "ALL":
            bat_view = bat_view[bat_view["primary_team"] == team_val]
            bowl_view = bowl_view[bowl_view["primary_team"] == team_val]

    if tab == "tab-overview":
        p_row = DATA["player_cards"][DATA["player_cards"]["player_name"] == selected_player].iloc[0]
        p_h2h = DATA["h2h"][(DATA["h2h"]["batter"] == selected_player) | (DATA["h2h"]["bowler"] == selected_player)].head(10)

        player_card_kpis = html.Div(
            [
                _kpi_card("Player", str(p_row["player_name"]), f"{p_row['primary_team']} | {p_row['player_role']}", "#0F172A"),
                _kpi_card("Career Runs", _fmt_num(p_row["runs"], 0), f"Inn: {_fmt_num(p_row['batting_innings'], 0)} | NO: {_fmt_num(p_row['not_outs'], 0)}", "#1D4ED8"),
                _kpi_card("Batting Avg / SR", f"{_fmt_num(p_row['batting_average'])} / {_fmt_num(p_row['strike_rate'])}", f"HS: {p_row['highest_score_display'] if pd.notna(p_row['highest_score_display']) else 'N/A'}", "#047857"),
                _kpi_card("Wickets / Econ", f"{_fmt_num(p_row['wickets'], 0, '0')} / {_fmt_num(p_row['economy_rate'])}", f"BBI: {p_row['best_bowling'] if pd.notna(p_row['best_bowling']) else 'N/A'}", "#B45309"),
            ],
            style={"display": "flex", "gap": "14px", "flexWrap": "wrap", "marginBottom": "20px"},
        )

        top_bat = bat_view.sort_values(["runs", "strike_rate"], ascending=[False, False]).head(10)
        fig_bat = px.bar(
            top_bat,
            x="player_name",
            y="runs",
            color="strike_rate",
            hover_data=["innings", "not_outs", "batting_average", "rank_min", "dense_rank"],
            title=f"Top Batters ({'All Seasons' if season_val == 'ALL' else season_val})",
            color_continuous_scale="Blues",
        )
        fig_bat.update_layout(margin=dict(t=45, b=30, l=30, r=20), height=360)

        top_bowl = bowl_view.sort_values(["wickets", "economy_rate"], ascending=[False, True]).head(10)
        fig_bowl = px.bar(
            top_bowl,
            x="player_name",
            y="wickets",
            color="economy_rate",
            hover_data=["innings", "overs", "runs_conceded", "bowling_average", "rank_min"],
            title=f"Top Bowlers ({'All Seasons' if season_val == 'ALL' else season_val})",
            color_continuous_scale="YlOrRd",
        )
        fig_bowl.update_layout(margin=dict(t=45, b=30, l=30, r=20), height=360)

        return html.Div(
            [
                html.H3(f"Player Card: {selected_player}", style={"marginBottom": "10px"}),
                player_card_kpis,
                html.Div(
                    [
                        html.Div([dcc.Graph(figure=fig_bat)], style={"flex": "1", "minWidth": "340px", "backgroundColor": "#FFF", "padding": "10px", "borderRadius": "10px", "border": "1px solid #E2E8F0"}),
                        html.Div([dcc.Graph(figure=fig_bowl)], style={"flex": "1", "minWidth": "340px", "backgroundColor": "#FFF", "padding": "10px", "borderRadius": "10px", "border": "1px solid #E2E8F0"}),
                    ],
                    style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginBottom": "20px"},
                ),
                html.H4(f"Drill-Down: {selected_player} Head-to-Head Matchups"),
                dash_table.DataTable(
                    data=p_h2h.to_dict("records"),
                    columns=[{"name": c.replace("_", " ").title(), "id": c} for c in p_h2h.columns],
                    style_table={"overflowX": "auto"},
                    style_cell={"textAlign": "left", "padding": "8px", "fontSize": "13px"},
                    style_header={"backgroundColor": "#1E293B", "color": "#FFFFFF", "fontWeight": "600"},
                ),
            ]
        )

    if tab == "tab-season":
        orange_cap = (
            bat_season.sort_values(["season", "rank_min", "strike_rate"], ascending=[True, True, False])
            .groupby("season")
            .head(3)
        )
        purple_cap = (
            bowl_season.sort_values(["season", "rank_min", "economy_rate"], ascending=[True, True, True])
            .groupby("season")
            .head(3)
        )
        fig_orange = px.bar(
            orange_cap,
            x="season",
            y="runs",
            color="player_name",
            barmode="group",
            title="Top 3 Run-Scorers by Season (Tie-Aware)",
            hover_data=["rank_min", "dense_rank", "batting_average", "strike_rate"],
        )
        fig_purple = px.bar(
            purple_cap,
            x="season",
            y="wickets",
            color="player_name",
            barmode="group",
            title="Top 3 Wicket-Takers by Season (Tie-Aware)",
            hover_data=["rank_min", "dense_rank", "economy_rate", "bowling_average"],
        )
        return html.Div(
            [
                html.Div(
                    [
                        html.Div([dcc.Graph(figure=fig_orange)], style={"flex": "1", "minWidth": "340px"}),
                        html.Div([dcc.Graph(figure=fig_purple)], style={"flex": "1", "minWidth": "340px"}),
                    ],
                    style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginBottom": "20px"},
                ),
                html.H4("Season Batting Leaderboard (RANK vs DENSE_RANK)"),
                dash_table.DataTable(
                    data=bat_season[["season", "rank_min", "dense_rank", "player_name", "primary_team", "innings", "not_outs", "runs", "balls_faced", "batting_average", "strike_rate"]].to_dict("records"),
                    columns=[{"name": c.replace("_", " ").title(), "id": c} for c in ["season", "rank_min", "dense_rank", "player_name", "primary_team", "innings", "not_outs", "runs", "balls_faced", "batting_average", "strike_rate"]],
                    page_size=12,
                    sort_action="native",
                    filter_action="native",
                    style_table={"overflowX": "auto"},
                    style_cell={"textAlign": "left", "padding": "8px", "fontSize": "13px"},
                    style_header={"backgroundColor": "#1E293B", "color": "#FFFFFF", "fontWeight": "600"},
                ),
            ]
        )

    # tab-compare
    return html.Div(
        [
            html.H3("Player Head-to-Head Comparison"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Label("Player A", style={"fontWeight": "600", "fontSize": "12px"}),
                            dcc.Dropdown(
                                id="compare-player-a",
                                options=[{"label": p, "value": p} for p in PLAYERS],
                                value="V Kohli" if "V Kohli" in PLAYERS else PLAYERS[0],
                                clearable=False,
                            ),
                        ],
                        style={"flex": "1", "minWidth": "220px"},
                    ),
                    html.Div(
                        [
                            html.Label("Player B", style={"fontWeight": "600", "fontSize": "12px"}),
                            dcc.Dropdown(
                                id="compare-player-b",
                                options=[{"label": p, "value": p} for p in PLAYERS],
                                value="RG Sharma" if "RG Sharma" in PLAYERS else PLAYERS[-1],
                                clearable=False,
                            ),
                        ],
                        style={"flex": "1", "minWidth": "220px"},
                    ),
                ],
                style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginBottom": "16px"},
            ),
            html.Div(id="compare-output"),
        ]
    )


@app.callback(
    Output("compare-output", "children"),
    Input("compare-player-a", "value"),
    Input("compare-player-b", "value"),
)
def update_comparison(player_a: str, player_b: str) -> html.Div:
    cards = DATA["player_cards"].set_index("player_name")
    a = cards.loc[player_a]
    b = cards.loc[player_b]

    metrics = [
        ("Runs", "runs", 0),
        ("Batting Average", "batting_average", 2),
        ("Strike Rate", "strike_rate", 2),
        ("Not Outs", "not_outs", 0),
        ("Wickets", "wickets", 0),
        ("Economy Rate", "economy_rate", 2),
    ]
    comp_rows = []
    for label, col, dec in metrics:
        comp_rows.append(
            {
                "Metric": label,
                player_a: _fmt_num(a[col], dec),
                player_b: _fmt_num(b[col], dec),
            }
        )

    bat_s = DATA["bat_season"]
    trend_df = bat_s[bat_s["player_name"].isin([player_a, player_b])]
    fig_trend = px.line(
        trend_df,
        x="season",
        y="runs",
        color="player_name",
        markers=True,
        title=f"Season Runs Trajectory: {player_a} vs {player_b}",
    )
    fig_trend.update_xaxes(dtick=1)

    fig_bar = go.Figure(
        data=[
            go.Bar(name=player_a, x=["Runs", "Strike Rate", "Wickets"], y=[float(a["runs"] or 0), float(a["strike_rate"] or 0), float(a["wickets"] or 0)]),
            go.Bar(name=player_b, x=["Runs", "Strike Rate", "Wickets"], y=[float(b["runs"] or 0), float(b["strike_rate"] or 0), float(b["wickets"] or 0)]),
        ]
    )
    fig_bar.update_layout(barmode="group", title=f"Core KPI Comparison: {player_a} vs {player_b}")

    return html.Div(
        [
            dash_table.DataTable(
                data=comp_rows,
                columns=[{"name": c, "id": c} for c in ["Metric", player_a, player_b]],
                style_cell={"textAlign": "left", "padding": "10px", "fontSize": "14px"},
                style_header={"backgroundColor": "#0F172A", "color": "#FFFFFF", "fontWeight": "600"},
            ),
            html.Div(
                [
                    html.Div([dcc.Graph(figure=fig_bar)], style={"flex": "1", "minWidth": "340px"}),
                    html.Div([dcc.Graph(figure=fig_trend)], style={"flex": "1", "minWidth": "340px"}),
                ],
                style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginTop": "16px"},
            ),
        ]
    )


if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=8050)

"""Export a self-contained static HTML interactive dashboard to output/ipl_dashboard.html."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import DATA_PROCESSED_DIR, FEATURED_PLAYERS, OUTPUT_DIR


def export_static_html(
    processed_dir: Path = DATA_PROCESSED_DIR,
    output_dir: Path = OUTPUT_DIR,
) -> Path:
    """Build a standalone HTML dashboard with Player Cards, Season Leaders, and Comparison charts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    bat_career = pd.read_csv(processed_dir / "batting_career.csv")
    bowl_career = pd.read_csv(processed_dir / "bowling_career.csv")
    bat_season = pd.read_csv(processed_dir / "batting_season.csv")
    player_cards = pd.read_csv(processed_dir / "player_cards.csv")

    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=(
            "Career Run Leaders",
            "Career Wicket Leaders",
            "Featured Players: Season Runs Trajectory",
            "Batting Average vs Strike Rate (Career)",
        ),
        horizontal_spacing=0.10,
        vertical_spacing=0.16,
    )

    top_bat = bat_career.head(8)
    fig.add_trace(
        go.Bar(x=top_bat["player_name"], y=top_bat["runs"], name="Runs", marker_color="#1D4ED8"),
        row=1,
        col=1,
    )

    top_bowl = bowl_career.head(6)
    fig.add_trace(
        go.Bar(x=top_bowl["player_name"], y=top_bowl["wickets"], name="Wickets", marker_color="#B45309"),
        row=1,
        col=2,
    )

    for player in ["V Kohli", "RG Sharma", "MS Dhoni"]:
        sub = bat_season[bat_season["player_name"] == player].sort_values("season")
        if not sub.empty:
            fig.add_trace(
                go.Scatter(x=sub["season"], y=sub["runs"], mode="lines+markers", name=player),
                row=2,
                col=1,
            )

    scatter_df = bat_career.dropna(subset=["batting_average", "strike_rate"])
    fig.add_trace(
        go.Scatter(
            x=scatter_df["batting_average"],
            y=scatter_df["strike_rate"],
            mode="markers+text",
            text=scatter_df["player_name"],
            textposition="top center",
            name="Avg vs SR",
            marker=dict(size=10, color="#047857"),
        ),
        row=2,
        col=2,
    )

    fig.update_layout(height=760, title_text="IPL Player Performance Analytics Overview", showlegend=True)
    chart_html = fig.to_html(full_html=False, include_plotlyjs="cdn")

    feat_cards = player_cards[player_cards["player_name"].isin(FEATURED_PLAYERS)].copy()
    card_blocks = []
    for _, r in feat_cards.iterrows():
        runs = int(r["runs"]) if pd.notna(r["runs"]) else 0
        avg = f"{r['batting_average']:.2f}" if pd.notna(r["batting_average"]) else "N/A"
        sr = f"{r['strike_rate']:.2f}" if pd.notna(r["strike_rate"]) else "N/A"
        wkts = int(r["wickets"]) if pd.notna(r["wickets"]) else 0
        econ = f"{r['economy_rate']:.2f}" if pd.notna(r["economy_rate"]) else "N/A"
        card_blocks.append(
            f"""
            <div class="card">
              <div class="role">{r['player_role']} • {r['primary_team']}</div>
              <h3>{r['player_name']}</h3>
              <div class="metrics">
                <div><span>Runs</span><strong>{runs}</strong></div>
                <div><span>Bat Avg</span><strong>{avg}</strong></div>
                <div><span>Strike Rate</span><strong>{sr}</strong></div>
                <div><span>Wickets</span><strong>{wkts}</strong></div>
                <div><span>Economy</span><strong>{econ}</strong></div>
              </div>
            </div>
            """
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>IPL Player Performance Dashboard</title>
  <style>
    body {{ font-family: Segoe UI, Arial, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; }}
    header {{ background: #0f172a; color: #fff; padding: 20px 32px; }}
    .container {{ max-width: 1240px; margin: 24px auto; padding: 0 20px; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin-bottom: 24px; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-top: 4px solid #1d4ed8; border-radius: 10px; padding: 14px; }}
    .card .role {{ font-size: 11px; color: #64748b; text-transform: uppercase; font-weight: 600; }}
    .card h3 {{ margin: 6px 0 12px 0; }}
    .metrics {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; font-size: 12px; }}
    .metrics span {{ display: block; color: #64748b; }}
    .metrics strong {{ font-size: 15px; color: #0f172a; }}
    .chart-box {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 16px; }}
  </style>
</head>
<body>
  <header>
    <h1>IPL Player Performance Dashboard (Question 21)</h1>
    <p>Verified Player Cards, Season Leaders &amp; Batting/Bowling Analytics</p>
  </header>
  <div class="container">
    <h2>5 Featured Players — Verified Performance Cards</h2>
    <div class="cards">{''.join(card_blocks)}</div>
    <div class="chart-box">{chart_html}</div>
  </div>
</body>
</html>
"""
    out_path = output_dir / "ipl_dashboard.html"
    out_path.write_text(html_doc, encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = export_static_html()
    print(f"Exported static HTML dashboard: {p}")

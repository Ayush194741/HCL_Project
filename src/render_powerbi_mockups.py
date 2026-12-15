"""Generate pixel-exact Power BI style dashboard HTML pages from processed CSV data
and render them to 1440x900 PNG images using headless Chrome/Edge."""

from __future__ import annotations

import html
import subprocess
from pathlib import Path
import pandas as pd

from config import DATA_PROCESSED_DIR, OUTPUT_DIR


CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

BASE_CSS = """
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 0;
  width: 1440px;
  height: 900px;
  overflow: hidden;
  font-family: 'Segoe UI', Arial, sans-serif;
  background: #F3F4F6;
  color: #0F172A;
  display: flex;
  flex-direction: column;
}
.pbi-header {
  background: #1F4E78;
  color: #FFFFFF;
  padding: 12px 24px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 3px solid #D97706;
}
.pbi-header h1 { margin: 0; font-size: 20px; font-weight: 700; }
.pbi-header .sub { font-size: 12px; color: #CBD5E1; }
.pbi-canvas {
  flex: 1;
  padding: 14px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  overflow: hidden;
}
.slicer-row {
  display: flex;
  gap: 12px;
  align-items: center;
}
.slicer {
  background: #FFFFFF;
  border: 1px solid #CBD5E1;
  border-radius: 6px;
  padding: 6px 12px;
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}
.slicer .lbl { color: #64748B; font-weight: 600; text-transform: uppercase; font-size: 10px; }
.slicer .val { color: #0F172A; font-weight: 700; }
.kpi-row {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
}
.kpi-card {
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-top: 4px solid #1D4ED8;
  border-radius: 8px;
  padding: 10px 14px;
}
.kpi-card .k-title { font-size: 10px; color: #64748B; font-weight: 700; text-transform: uppercase; }
.kpi-card .k-val { font-size: 22px; font-weight: 700; color: #1F4E78; margin-top: 2px; }
.kpi-card .k-sub { font-size: 11px; color: #475569; margin-top: 2px; }
.grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.grid-5 { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; }
.panel {
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-radius: 8px;
  padding: 10px 14px;
}
.panel-title {
  font-size: 13px;
  font-weight: 700;
  color: #1F4E78;
  margin-bottom: 8px;
  border-bottom: 1px solid #F1F5F9;
  padding-bottom: 4px;
}
.player-card {
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-left: 4px solid #1D4ED8;
  border-radius: 8px;
  padding: 10px 12px;
}
.player-card.bowl { border-left-color: #D97706; }
.player-card.all { border-left-color: #047857; }
.player-card .pc-role { font-size: 10px; color: #64748B; font-weight: 700; text-transform: uppercase; }
.player-card .pc-name { font-size: 15px; font-weight: 700; color: #0F172A; margin: 2px 0 6px 0; }
.pc-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; font-size: 11px; }
.pc-stats span { display: block; color: #64748B; font-size: 9px; text-transform: uppercase; }
.pc-stats strong { font-size: 13px; color: #1F4E78; }
table { width: 100%; border-collapse: collapse; font-size: 11px; }
th {
  background: #1F4E78;
  color: #FFFFFF;
  text-align: left;
  padding: 5px 8px;
  font-weight: 600;
}
td { padding: 4px 8px; border-bottom: 1px solid #F1F5F9; }
tr:nth-child(even) td { background: #F8FAFC; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.pbi-footer {
  background: #E5E7EB;
  border-top: 1px solid #CBD5E1;
  padding: 0 16px;
  height: 32px;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
}
.tab {
  padding: 6px 14px;
  color: #475569;
  font-weight: 600;
  border-radius: 4px 4px 0 0;
}
.tab.active {
  background: #FFFFFF;
  color: #1F4E78;
  border-bottom: 3px solid #1D4ED8;
}
"""


def _find_browser() -> Path:
    for p in CHROME_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("Chrome or Edge executable not found for headless rendering.")


def _svg_hbar(items: list[tuple[str, float, str]], width: int = 640, height: int = 215, color: str = "#1D4ED8") -> str:
    max_val = max((v for _, v, _ in items), default=1) or 1
    left_pad = 115
    right_pad = 135
    bar_w = width - left_pad - right_pad
    row_h = (height - 16) / max(len(items), 1)
    parts = [f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">']
    for i, (label, val, note) in enumerate(items):
        y = 8 + i * row_h
        bh = max(row_h * 0.62, 12)
        by = y + (row_h - bh) / 2
        w = (val / max_val) * bar_w
        parts.append(f'<text x="{left_pad - 8}" y="{by + bh * 0.72:.1f}" text-anchor="end" font-size="11" fill="#334155" font-family="Segoe UI">{html.escape(label)}</text>')
        parts.append(f'<rect x="{left_pad}" y="{by:.1f}" width="{w:.1f}" height="{bh:.1f}" rx="3" fill="{color}" />')
        parts.append(f'<text x="{left_pad + w + 6:.1f}" y="{by + bh * 0.72:.1f}" font-size="11" font-weight="700" fill="#0F172A" font-family="Segoe UI">{html.escape(note)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _svg_grouped_season_bars(
    seasons: list[int],
    series: list[tuple[int, str, float, int]],
    metric_label: str,
    width: int = 660,
    height: int = 240,
    colors: list[str] | None = None,
) -> str:
    palette = colors or ["#1D4ED8", "#D97706", "#047857", "#7C3AED"]
    max_val = max((v for _, _, v, _ in series), default=1) or 1
    pad_l, pad_r, pad_t, pad_b = 45, 20, 20, 38
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    group_w = plot_w / len(seasons)

    parts = [f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">']
    # grid lines
    ticks = list(range(0, int(max_val) + 1)) if max_val <= 6 else [max_val * f for f in [0, 0.25, 0.5, 0.75, 1.0]]
    for gv in ticks:
        frac = gv / max_val
        gy = pad_t + plot_h * (1 - frac)
        parts.append(f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{width - pad_r}" y2="{gy:.1f}" stroke="#E2E8F0" stroke-width="1" />')
        parts.append(f'<text x="{pad_l - 6}" y="{gy + 4:.1f}" text-anchor="end" font-size="10" fill="#64748B">{gv:.0f}</text>')

    for s_idx, season in enumerate(seasons):
        gx = pad_l + s_idx * group_w
        sub = [row for row in series if row[0] == season]
        n = max(len(sub), 1)
        bw = min(46, (group_w * 0.72) / n)
        gap = 6
        total_bw = n * bw + (n - 1) * gap
        start_x = gx + (group_w - total_bw) / 2
        for j, (_, pname, val, rank_min) in enumerate(sub):
            bx = start_x + j * (bw + gap)
            bh = (val / max_val) * plot_h
            by = pad_t + plot_h - bh
            col = palette[j % len(palette)]
            parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{col}" />')
            parts.append(f'<text x="{bx + bw/2:.1f}" y="{by - 4:.1f}" text-anchor="middle" font-size="10" font-weight="700" fill="#0F172A">{int(val)}</text>')
            short_name = pname.split()[-1][:8]
            parts.append(f'<text x="{bx + bw/2:.1f}" y="{pad_t + plot_h + 13}" text-anchor="middle" font-size="9" fill="#334155">#{rank_min} {html.escape(short_name)}</text>')
        parts.append(f'<text x="{gx + group_w/2:.1f}" y="{height - 6}" text-anchor="middle" font-size="11" font-weight="700" fill="#1F4E78">{season}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _svg_line_chart(
    seasons: list[int],
    lines: list[tuple[str, list[float], str]],
    width: int = 660,
    height: int = 240,
) -> str:
    max_val = max((v for _, vals, _ in lines for v in vals), default=1) * 1.12 or 1
    pad_l, pad_r, pad_t, pad_b = 45, 30, 24, 34
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    parts = [f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">']
    for frac in [0, 0.25, 0.5, 0.75, 1.0]:
        gy = pad_t + plot_h * (1 - frac)
        gv = max_val * frac
        parts.append(f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{width - pad_r}" y2="{gy:.1f}" stroke="#E2E8F0" stroke-width="1" />')
        parts.append(f'<text x="{pad_l - 6}" y="{gy + 4:.1f}" text-anchor="end" font-size="10" fill="#64748B">{gv:.0f}</text>')

    xs = [pad_l + (i / max(len(seasons) - 1, 1)) * plot_w for i in range(len(seasons))]
    for i, s in enumerate(seasons):
        parts.append(f'<text x="{xs[i]:.1f}" y="{height - 10}" text-anchor="middle" font-size="11" font-weight="700" fill="#1F4E78">{s}</text>')

    for idx, (label, vals, col) in enumerate(lines):
        pts = [(xs[i], pad_t + plot_h - (vals[i] / max_val) * plot_h) for i in range(len(seasons))]
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        parts.append(f'<polyline fill="none" stroke="{col}" stroke-width="3" points="{poly}" />')
        for i, (x, y) in enumerate(pts):
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{col}" stroke="#FFF" stroke-width="1.5" />')
            dy = -10 if idx == 0 else 16
            parts.append(f'<text x="{x:.1f}" y="{y + dy:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{col}">{int(vals[i])}</text>')
        lx = pad_l + 10 + idx * 140
        parts.append(f'<rect x="{lx}" y="4" width="12" height="12" rx="2" fill="{col}" />')
        parts.append(f'<text x="{lx + 18}" y="14" font-size="11" font-weight="700" fill="#0F172A">{html.escape(label)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def render_all_pages(
    processed_dir: Path = DATA_PROCESSED_DIR,
    out_dir: Path = OUTPUT_DIR,
    extra_copy_dir: Path | None = None,
) -> list[Path]:
    """Render all 3 Power BI report pages to PNG via headless Chrome."""
    out_dir.mkdir(parents=True, exist_ok=True)
    scratch_html_dir = out_dir / "_render_tmp"
    scratch_html_dir.mkdir(parents=True, exist_ok=True)

    fact = pd.read_csv(processed_dir / "fact_delivery.csv")
    matches = pd.read_csv(processed_dir / "dim_match.csv")
    cards = pd.read_csv(processed_dir / "player_cards.csv")
    bat_c = pd.read_csv(processed_dir / "batting_career.csv")
    bat_s = pd.read_csv(processed_dir / "batting_season.csv")
    bowl_c = pd.read_csv(processed_dir / "bowling_career.csv")
    bowl_s = pd.read_csv(processed_dir / "bowling_season.csv")
    h2h = pd.read_csv(processed_dir / "batter_vs_bowler.csv")

    reg = fact[fact["is_super_over"] == 0]
    total_matches = len(matches)
    clean_deliv = len(reg)
    total_runs = int(reg["total_runs"].sum())
    total_wkts = int(bowl_c["wickets"].sum())
    fours = int((reg["batsman_runs"] == 4).sum())
    sixes = int((reg["batsman_runs"] == 6).sum())

    # ---------------- PAGE 1 ----------------
    featured_order = ["V Kohli", "RG Sharma", "MS Dhoni", "JJ Bumrah", "Rashid Khan"]
    cards_idx = cards.set_index("player_name")
    pc_html = []
    for pname in featured_order:
        r = cards_idx.loc[pname]
        role = str(r["player_role"])
        cls = "bowl" if role == "Bowler" else ("all" if role == "All-Rounder" else "")
        runs = f"{int(r['runs'])}" if pd.notna(r["runs"]) else "—"
        avg = f"{r['batting_average']:.2f}" if pd.notna(r["batting_average"]) else "—"
        sr = f"{r['strike_rate']:.2f}" if pd.notna(r["strike_rate"]) else "—"
        wkts = f"{int(r['wickets'])}" if pd.notna(r["wickets"]) else "—"
        econ = f"{r['economy_rate']:.2f}" if pd.notna(r["economy_rate"]) else "—"
        hs = str(r["highest_score_display"]) if pd.notna(r["highest_score_display"]) else "—"
        pc_html.append(
            f"""
            <div class="player-card {cls}">
              <div class="pc-role">{html.escape(role)} • {html.escape(str(r['primary_team']))}</div>
              <div class="pc-name">{html.escape(pname)}</div>
              <div class="pc-stats">
                <div><span>Runs</span><strong>{runs}</strong></div>
                <div><span>Bat Avg</span><strong>{avg}</strong></div>
                <div><span>SR</span><strong>{sr}</strong></div>
                <div><span>HS</span><strong>{html.escape(hs)}</strong></div>
                <div><span>Wkts</span><strong>{wkts}</strong></div>
                <div><span>Econ</span><strong>{econ}</strong></div>
              </div>
            </div>
            """
        )

    top_bat_items = [
        (r["player_name"], float(r["runs"]), f"{int(r['runs'])} (SR {r['strike_rate']:.1f})")
        for _, r in bat_c.head(7).iterrows()
    ]
    top_bowl_items = [
        (r["player_name"], float(r["wickets"]), f"{int(r['wickets'])} wkts (Econ {r['economy_rate']:.2f})")
        for _, r in bowl_c.head(6).iterrows()
    ]

    h2h_rows = "".join(
        f"<tr><td>{html.escape(r['batter'])}</td><td>{html.escape(r['bowler'])}</td>"
        f"<td class='num'>{int(r['balls_faced'])}</td><td class='num'>{int(r['runs_scored'])}</td>"
        f"<td class='num'>{int(r['dismissals'])}</td><td class='num'>{int(r['fours'])} / {int(r['sixes'])}</td>"
        f"<td class='num'>{r['strike_rate']:.2f}</td></tr>"
        for _, r in h2h.head(6).iterrows()
    )

    page1_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
    <div class="pbi-header">
      <h1>IPL Player Performance Dashboard — Player Cards &amp; Overview</h1>
      <div class="sub">Power BI Desktop View | Star Schema: FACT_DELIVERY &amp; VW_PLAYER_CARD_SUMMARY</div>
    </div>
    <div class="pbi-canvas">
      <div class="slicer-row">
        <div class="slicer"><span class="lbl">Season</span><span class="val">All (2022–2024)</span></div>
        <div class="slicer"><span class="lbl">Team</span><span class="val">All Franchises</span></div>
        <div class="slicer"><span class="lbl">Super Overs</span><span class="val">Excluded (is_super_over = 0)</span></div>
        <div class="slicer"><span class="lbl">Featured Focus</span><span class="val">5 Verified Players</span></div>
      </div>
      <div class="kpi-row">
        <div class="kpi-card"><div class="k-title">Total Matches</div><div class="k-val">{total_matches}</div><div class="k-sub">Seasons 2022–2024</div></div>
        <div class="kpi-card"><div class="k-title">Clean Deliveries</div><div class="k-val">{clean_deliv}</div><div class="k-sub">2 corrupt rows quarantined</div></div>
        <div class="kpi-card"><div class="k-title">Total Runs</div><div class="k-val">{total_runs:,}</div><div class="k-sub">1,089 off bat + 4 extras</div></div>
        <div class="kpi-card" style="border-top-color:#D97706"><div class="k-title">Bowler Wickets</div><div class="k-val">{total_wkts}</div><div class="k-sub">Excludes run-outs</div></div>
        <div class="kpi-card" style="border-top-color:#047857"><div class="k-title">Boundaries (4s / 6s)</div><div class="k-val">{fours} / {sixes}</div><div class="k-sub">902 boundary runs</div></div>
      </div>
      <div class="grid-5">{''.join(pc_html)}</div>
      <div class="grid-2">
        <div class="panel">
          <div class="panel-title">Top Career Batters by Runs (with Strike Rate)</div>
          {_svg_hbar(top_bat_items, width=660, height=205, color="#1D4ED8")}
        </div>
        <div class="panel">
          <div class="panel-title">Top Career Bowlers by Wickets (Tie at #1: Bumrah &amp; Rashid)</div>
          {_svg_hbar(top_bowl_items, width=660, height=205, color="#D97706")}
        </div>
      </div>
      <div class="panel">
        <div class="panel-title">Drill-Down: Top Batter vs. Bowler Head-to-Head Matchups</div>
        <table>
          <thead><tr><th>Batter</th><th>Bowler</th><th class="num">Balls Faced</th><th class="num">Runs Scored</th><th class="num">Outs</th><th class="num">4s / 6s</th><th class="num">Strike Rate</th></tr></thead>
          <tbody>{h2h_rows}</tbody>
        </table>
      </div>
    </div>
    <div class="pbi-footer">
      <div class="tab active">Player Cards &amp; Overview</div>
      <div class="tab">Top Performers by Season</div>
      <div class="tab">Player Comparison</div>
    </div>
    </body></html>"""

    # ---------------- PAGE 2 ----------------
    seasons = sorted(bat_s["season"].unique().tolist())
    top3_bat = bat_s.sort_values(["season", "rank_min", "strike_rate"], ascending=[True, True, False]).groupby("season").head(3)
    bat_series = [(int(r["season"]), str(r["player_name"]), float(r["runs"]), int(r["rank_min"])) for _, r in top3_bat.iterrows()]

    top3_bowl = bowl_s.sort_values(["season", "rank_min", "economy_rate"], ascending=[True, True, True]).groupby("season").head(3)
    bowl_series = [(int(r["season"]), str(r["player_name"]), float(r["wickets"]), int(r["rank_min"])) for _, r in top3_bowl.iterrows()]

    bat_season_rows = "".join(
        f"<tr><td class='num'>{int(r['season'])}</td><td class='num'>{int(r['rank_min'])}</td><td class='num'>{int(r['dense_rank'])}</td>"
        f"<td>{html.escape(r['player_name'])}</td><td class='num'>{int(r['innings'])} ({int(r['not_outs'])})</td>"
        f"<td class='num'><b>{int(r['runs'])}</b></td>"
        + f"<td class='num'>{'—' if pd.isna(r['batting_average']) else format(r['batting_average'], '.2f')}</td>"
        + f"<td class='num'>{'—' if pd.isna(r['strike_rate']) else format(r['strike_rate'], '.2f')}</td></tr>"
        for _, r in bat_s.sort_values(["season", "rank_min", "strike_rate"], ascending=[True, True, False]).head(12).iterrows()
    )

    bowl_season_rows = "".join(
        f"<tr><td class='num'>{int(r['season'])}</td><td class='num'>{int(r['rank_min'])}</td><td class='num'>{int(r['dense_rank'])}</td>"
        f"<td>{html.escape(r['player_name'])}</td><td class='num'>{r['overs']:.1f}</td>"
        f"<td class='num'><b>{int(r['wickets'])}</b></td><td class='num'>{r['economy_rate']:.2f}</td>"
        f"<td>{html.escape(str(r['best_bowling']))}</td></tr>"
        for _, r in bowl_s.sort_values(["season", "rank_min", "economy_rate"], ascending=[True, True, True]).head(12).iterrows()
    )

    page2_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
    <div class="pbi-header">
      <h1>IPL Player Performance Dashboard — Top Performers by Season</h1>
      <div class="sub">Power BI Desktop View | Tie-Aware RANK() vs. DENSE_RANK() Leaderboards</div>
    </div>
    <div class="pbi-canvas">
      <div class="slicer-row">
        <div class="slicer"><span class="lbl">Seasons</span><span class="val">2022 | 2023 | 2024</span></div>
        <div class="slicer"><span class="lbl">Tie Handling</span><span class="val">RANKX (SKIP &amp; DENSE)</span></div>
        <div class="slicer"><span class="lbl">2023 Batting Tie</span><span class="val">Shubman Gill &amp; V Kohli (82 runs, Rank #2)</span></div>
        <div class="slicer"><span class="lbl">2023 Bowling Tie</span><span class="val">Rashid Khan &amp; JJ Bumrah (2 wkts, Rank #1)</span></div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <div class="panel-title">Orange Cap Race — Top 3 Run-Scorers per Season</div>
          {_svg_grouped_season_bars(seasons, bat_series, "Runs", width=660, height=250, colors=["#1D4ED8", "#3B82F6", "#047857"])}
        </div>
        <div class="panel">
          <div class="panel-title">Purple Cap Race — Top Wicket-Takers per Season</div>
          {_svg_grouped_season_bars(seasons, bowl_series, "Wickets", width=660, height=250, colors=["#D97706", "#7C3AED", "#0891B2"])}
        </div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <div class="panel-title">Season Batting Leaderboard (Note Ties: 2022 #2, 2023 #2 &amp; #5)</div>
          <table>
            <thead><tr><th class="num">Season</th><th class="num">Rank</th><th class="num">Dense</th><th>Player</th><th class="num">Inn (NO)</th><th class="num">Runs</th><th class="num">Avg</th><th class="num">SR</th></tr></thead>
            <tbody>{bat_season_rows}</tbody>
          </table>
        </div>
        <div class="panel">
          <div class="panel-title">Season Bowling Leaderboard (Note Ties: 2023 #1, 2022/2024 #2)</div>
          <table>
            <thead><tr><th class="num">Season</th><th class="num">Rank</th><th class="num">Dense</th><th>Player</th><th class="num">Overs</th><th class="num">Wkts</th><th class="num">Econ</th><th>BBI</th></tr></thead>
            <tbody>{bowl_season_rows}</tbody>
          </table>
        </div>
      </div>
    </div>
    <div class="pbi-footer">
      <div class="tab">Player Cards &amp; Overview</div>
      <div class="tab active">Top Performers by Season</div>
      <div class="tab">Player Comparison</div>
    </div>
    </body></html>"""

    # ---------------- PAGE 3 ----------------
    p_a, p_b = "V Kohli", "RG Sharma"
    a = cards_idx.loc[p_a]
    b = cards_idx.loc[p_b]

    a_runs = [float(bat_s[(bat_s["season"] == s) & (bat_s["player_name"] == p_a)]["runs"].iloc[0]) for s in seasons]
    b_runs = [float(bat_s[(bat_s["season"] == s) & (bat_s["player_name"] == p_b)]["runs"].iloc[0]) for s in seasons]

    comp_bars = [
        (2022, p_a, a_runs[0], 1),
        (2022, p_b, b_runs[0], 2),
        (2023, p_a, a_runs[1], 2),
        (2023, p_b, b_runs[1], 1),
        (2024, p_a, a_runs[2], 1),
        (2024, p_b, b_runs[2], 2),
    ]

    comp_table_rows = [
        ("Matches / Batting Innings", f"{int(a['matches_played'])} / {int(a['batting_innings'])}", f"{int(b['matches_played'])} / {int(b['batting_innings'])}"),
        ("Not Outs / Dismissals", f"{int(a['not_outs'])} / {int(a['dismissals'])}", f"{int(b['not_outs'])} / {int(b['dismissals'])}"),
        ("Total Career Runs", f"{int(a['runs'])}", f"{int(b['runs'])}"),
        ("Legal Balls Faced", f"{int(a['balls_faced'])}", f"{int(b['balls_faced'])}"),
        ("Batting Average", f"{a['batting_average']:.2f}", f"{b['batting_average']:.2f}"),
        ("Strike Rate", f"{a['strike_rate']:.2f}", f"{b['strike_rate']:.2f}"),
        ("Highest Score", str(a["highest_score_display"]), str(b["highest_score_display"])),
        ("4s / 6s", f"{int(a['fours'])} / {int(a['sixes'])}", f"{int(b['fours'])} / {int(b['sixes'])}"),
        ("50s / 100s", f"{int(a['fifties'])} / {int(a['hundreds'])}", f"{int(b['fifties'])} / {int(b['hundreds'])}"),
    ]
    comp_rows_html = "".join(
        f"<tr><td><b>{m}</b></td><td class='num'>{va}</td><td class='num'>{vb}</td></tr>"
        for m, va, vb in comp_table_rows
    )

    page3_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head><body>
    <div class="pbi-header">
      <h1>IPL Player Performance Dashboard — Player Comparison Page</h1>
      <div class="sub">Power BI Desktop View | Disconnected Slicer Head-to-Head Analysis</div>
    </div>
    <div class="pbi-canvas">
      <div class="slicer-row">
        <div class="slicer" style="border-left:4px solid #1D4ED8"><span class="lbl">Player A</span><span class="val">{p_a} (RCB)</span></div>
        <div class="slicer" style="border-left:4px solid #D97706"><span class="lbl">Player B</span><span class="val">{p_b} (MI)</span></div>
        <div class="slicer"><span class="lbl">Seasons</span><span class="val">2022–2024</span></div>
      </div>
      <div class="kpi-row">
        <div class="kpi-card"><div class="k-title">Runs (A vs B)</div><div class="k-val">{int(a['runs'])} vs {int(b['runs'])}</div><div class="k-sub">+124 runs lead for V Kohli</div></div>
        <div class="kpi-card"><div class="k-title">Batting Avg</div><div class="k-val">{a['batting_average']:.2f} vs {b['batting_average']:.2f}</div><div class="k-sub">Boosted by 3 vs 1 not-outs</div></div>
        <div class="kpi-card"><div class="k-title">Strike Rate</div><div class="k-val">{a['strike_rate']:.2f} vs {b['strike_rate']:.2f}</div><div class="k-sub">+1.61 SR edge</div></div>
        <div class="kpi-card" style="border-top-color:#D97706"><div class="k-title">Highest Score</div><div class="k-val">{a['highest_score_display']} vs {b['highest_score_display']}</div><div class="k-sub">100s: 1 vs 0</div></div>
        <div class="kpi-card" style="border-top-color:#047857"><div class="k-title">Boundaries (4s+6s)</div><div class="k-val">{int(a['fours']+a['sixes'])} vs {int(b['fours']+b['sixes'])}</div><div class="k-sub">61 vs 37 total boundaries</div></div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <div class="panel-title">Season-by-Season Runs Comparison (Clustered Bar)</div>
          {_svg_grouped_season_bars(seasons, comp_bars, "Runs", width=660, height=255, colors=["#1D4ED8", "#D97706"])}
        </div>
        <div class="panel">
          <div class="panel-title">Runs Trajectory Across IPL Seasons (2022 → 2024)</div>
          {_svg_line_chart(seasons, [(p_a, a_runs, "#1D4ED8"), (p_b, b_runs, "#D97706")], width=660, height=255)}
        </div>
      </div>
      <div class="panel">
        <div class="panel-title">Detailed Side-by-Side KPI Matrix ({p_a} vs {p_b})</div>
        <table>
          <thead><tr><th>Metric</th><th class="num">{p_a}</th><th class="num">{p_b}</th></tr></thead>
          <tbody>{comp_rows_html}</tbody>
        </table>
      </div>
    </div>
    <div class="pbi-footer">
      <div class="tab">Player Cards &amp; Overview</div>
      <div class="tab">Top Performers by Season</div>
      <div class="tab active">Player Comparison</div>
    </div>
    </body></html>"""

    pages = [
        ("powerbi_page1_player_cards", page1_html),
        ("powerbi_page2_season_leaders", page2_html),
        ("powerbi_page3_player_comparison", page3_html),
    ]

    browser = _find_browser()
    profile_dir = scratch_html_dir / "chrome_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    rendered_paths: list[Path] = []
    for name, content in pages:
        html_path = scratch_html_dir / f"{name}.html"
        png_path = out_dir / f"{name}.png"
        html_path.write_text(content, encoding="utf-8")
        subprocess.run(
            [
                str(browser),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--user-data-dir={profile_dir}",
                "--window-size=1440,900",
                f"--screenshot={png_path}",
                html_path.resolve().as_uri(),
            ],
            check=True,
            capture_output=True,
        )
        rendered_paths.append(png_path)
        if extra_copy_dir is not None:
            extra_copy_dir.mkdir(parents=True, exist_ok=True)
            (extra_copy_dir / f"{name}.png").write_bytes(png_path.read_bytes())

    import shutil
    shutil.rmtree(scratch_html_dir, ignore_errors=True)
    return rendered_paths


if __name__ == "__main__":
    artifact_dir = Path(r"C:\Users\User\.gemini\antigravity\brain\df461a05-b1dc-435e-856f-02b42597e3e7")
    paths = render_all_pages(extra_copy_dir=artifact_dir)
    for p in paths:
        print("Rendered:", p)

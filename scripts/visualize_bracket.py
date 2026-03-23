#!/usr/bin/env python3
"""
Visualize a single simulation's bracket results as an image or text file.

Usage:
  python scripts/visualize_bracket.py --input sim_results/sim_results.csv --output sim_results/bracket.png
  python scripts/visualize_bracket.py --input sim_results/run.csv --output sim_results/bracket.txt --format text
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path


def load_simulation_rows(csv_path: Path, simulation_id: int) -> list[dict]:
    with csv_path.open("r", newline="") as f:
        reader = csv.DictReader(f)
        return [r for r in reader if int(r.get("simulation_id", 0)) == simulation_id]


def _shorten(name: str, max_len: int = 14) -> str:
    if len(name) <= max_len:
        return name
    return name[: max_len - 1] + "…"


def render_text(rows: list[dict], year: int) -> str:
    """Render bracket as ASCII text."""
    lines: list[str] = []
    region_order = ["East", "West", "South", "Midwest"]

    def team_str(r: dict, side: str) -> str:
        name = r.get(f"team_{side}_name") or r.get(f"team_{side}_id", "")
        winner = r.get("winner_team_id")
        tid = r.get(f"team_{side}_id", "")
        is_winner = winner == tid
        prefix = "► " if is_winner else "  "
        return f"{prefix}{_shorten(name, 18)} ({r.get(f'seed_{side}', '')})"

    for region in region_order:
        region_rows = [r for r in rows if r.get("region") == region]
        if not region_rows:
            continue

        lines.append("")
        lines.append(f"═══ {region.upper()} ═══")
        lines.append("")

        round_names = {"64": "R64", "32": "R32", "16": "S16", "8": "E8"}
        for round_of in ["64", "32", "16", "8"]:
            rnd_rows = [r for r in region_rows if r.get("round_of") == round_of]
            if not rnd_rows:
                continue
            lines.append(f"  --- {round_names.get(round_of, round_of)} ---")
            for r in rnd_rows:
                lines.append(f"    {team_str(r, 'a')}  vs  {team_str(r, 'b')}")
                lines.append(f"       Winner: {_shorten(r.get('winner_team_name', '') or r.get('winner_team_id', ''), 20)}")
            lines.append("")

    # Final Four
    f4_rows = [r for r in rows if r.get("region") == "FinalFour"]
    lines.append("")
    lines.append("═══ FINAL FOUR ═══")
    lines.append("")
    for r in f4_rows:
        lines.append(f"  {team_str(r, 'a')}  vs  {team_str(r, 'b')}")
        lines.append(f"     Winner: {_shorten(r.get('winner_team_name', '') or r.get('winner_team_id', ''), 20)}")
    lines.append("")

    # Championship
    champ_rows = [r for r in rows if r.get("region") == "Champ"]
    if champ_rows:
        r = champ_rows[0]
        lines.append("═══ CHAMPIONSHIP ═══")
        lines.append("")
        lines.append(f"  {team_str(r, 'a')}  vs  {team_str(r, 'b')}")
        lines.append("")
        lines.append(f"  ★ CHAMPION: {_shorten(r.get('winner_team_name', '') or r.get('winner_team_id', ''), 24)} ★")
        lines.append("")

    header = f"March Madness {year} - Simulation Bracket"
    return "\n".join([header, "=" * len(header), ""] + lines)


def render_image(rows: list[dict], year: int, output_path: Path) -> None:
    """Render bracket as PNG image using matplotlib."""
    try:
        import matplotlib.pyplot as plt
        import matplotlib.patches as mpatches
    except ImportError:
        raise SystemExit(
            "matplotlib is required for image output. Install with: pip install matplotlib"
        ) from None

    fig = plt.figure(figsize=(24, 14))
    gs = fig.add_gridspec(3, 2, height_ratios=[1.0, 1.0, 0.36], hspace=0.3, wspace=0.12)

    region_order = ["East", "West", "South", "Midwest"]
    region_colors = {"East": "#e8f4f8", "West": "#fff3e0", "South": "#f3e5f5", "Midwest": "#e8f5e9"}
    region_axes = {
        "East": fig.add_subplot(gs[0, 0]),
        "West": fig.add_subplot(gs[0, 1]),
        "South": fig.add_subplot(gs[1, 0]),
        "Midwest": fig.add_subplot(gs[1, 1]),
    }
    summary_ax = fig.add_subplot(gs[2, :])

    r64_order = [(1, 16), (8, 9), (5, 12), (4, 13), (6, 11), (3, 14), (7, 10), (2, 15)]

    def team_label(r: dict, side: str, name_len: int = 15) -> str:
        name = r.get(f"team_{side}_name") or r.get(f"team_{side}_id", "?")
        seed = r.get(f"seed_{side}", "")
        return f"{seed} {_shorten(str(name), name_len)}"

    def winner_label(r: dict, name_len: int = 16) -> str:
        return _shorten(str(r.get("winner_team_name", "") or r.get("winner_team_id", "?")), name_len)

    def game_index(round_of: int, row: dict) -> int:
        game_id = str(row.get("game_id", ""))
        if round_of == 64:
            try:
                return r64_order.index((int(row["seed_a"]), int(row["seed_b"])))
            except (ValueError, KeyError):
                return 0
        m = re.search(r"-G(\d+)-", game_id)
        return int(m.group(1)) if m else 0

    def sorted_round_games(region_rows: list[dict], round_of: int) -> list[dict]:
        games = [r for r in region_rows if int(r.get("round_of", 0)) == round_of]
        return sorted(games, key=lambda r: game_index(round_of, r))

    def draw_region(ax, region: str):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.set_title(f"{region} Region", fontsize=14, fontweight="bold", pad=10)

        region_rows = [r for r in rows if r.get("region") == region]
        if not region_rows:
            ax.text(0.5, 0.5, "No data", ha="center", va="center")
            return None

        r64 = sorted_round_games(region_rows, 64)
        r32 = sorted_round_games(region_rows, 32)
        s16 = sorted_round_games(region_rows, 16)
        e8 = sorted_round_games(region_rows, 8)
        if not (len(r64) == 8 and len(r32) == 4 and len(s16) == 2 and len(e8) == 1):
            ax.text(0.5, 0.5, "Incomplete region data", ha="center", va="center")
            return None

        x = {64: 0.06, 32: 0.34, 16: 0.60, 8: 0.83}
        y = {
            64: [0.93 - i * (0.86 / 7) for i in range(8)],
            32: [0.93 - i * (0.86 / 3) for i in range(4)],
            16: [0.93 - i * (0.86 / 1) for i in range(2)],
            8: [0.50],
        }
        box_w = 0.22
        box_h = 0.065

        bg = region_colors.get(region, "#f5f5f5")

        def draw_game(round_of: int, idx: int, game: dict):
            cx = x[round_of]
            cy = y[round_of][idx]
            rect = mpatches.FancyBboxPatch(
                (cx - box_w / 2, cy - box_h / 2),
                box_w,
                box_h,
                boxstyle="round,pad=0.015",
                facecolor=bg,
                edgecolor="#444",
                linewidth=0.7,
            )
            ax.add_patch(rect)
            ax.text(cx - box_w * 0.45, cy + 0.010, team_label(game, "a"), fontsize=7.2, va="center", ha="left")
            ax.text(cx - box_w * 0.45, cy - 0.013, team_label(game, "b"), fontsize=7.2, va="center", ha="left")
            ax.text(cx + box_w * 0.05, cy - 0.001, f"→ {winner_label(game)}", fontsize=6.7, va="center", ha="left")

        for i, g in enumerate(r64):
            draw_game(64, i, g)
        for i, g in enumerate(r32):
            draw_game(32, i, g)
        for i, g in enumerate(s16):
            draw_game(16, i, g)
        draw_game(8, 0, e8[0])

        # Connectors
        def connect(x1, y1, x2, y2):
            mid_x = (x1 + x2) / 2
            ax.plot([x1, mid_x], [y1, y1], color="#666", lw=0.8)
            ax.plot([mid_x, mid_x], [y1, y2], color="#666", lw=0.8)
            ax.plot([mid_x, x2], [y2, y2], color="#666", lw=0.8)

        # 64 -> 32
        for i in range(4):
            y_target = y[32][i]
            connect(x[64] + box_w / 2, y[64][2 * i], x[32] - box_w / 2, y_target)
            connect(x[64] + box_w / 2, y[64][2 * i + 1], x[32] - box_w / 2, y_target)
        # 32 -> 16
        for i in range(2):
            y_target = y[16][i]
            connect(x[32] + box_w / 2, y[32][2 * i], x[16] - box_w / 2, y_target)
            connect(x[32] + box_w / 2, y[32][2 * i + 1], x[16] - box_w / 2, y_target)
        # 16 -> 8
        connect(x[16] + box_w / 2, y[16][0], x[8] - box_w / 2, y[8][0])
        connect(x[16] + box_w / 2, y[16][1], x[8] - box_w / 2, y[8][0])

        return e8[0]

    elite8_by_region: dict[str, dict] = {}
    for region in region_order:
        result = draw_region(region_axes[region], region)
        if result is not None:
            elite8_by_region[region] = result

    # Bottom summary section: Final Four + champion
    summary_ax.set_xlim(0, 1)
    summary_ax.set_ylim(0, 1)
    summary_ax.axis("off")
    summary_ax.set_title("Final Four and Championship", fontsize=13, fontweight="bold", pad=6)

    f4_rows = sorted([r for r in rows if r.get("region") == "FinalFour"], key=lambda r: game_index(4, r))
    champ_rows = [r for r in rows if r.get("region") == "Champ"]

    if len(f4_rows) >= 2:
        for i, r in enumerate(f4_rows[:2]):
            y0 = 0.68 - i * 0.32
            summary_ax.text(
                0.10,
                y0,
                f"{team_label(r, 'a', 18)} vs {team_label(r, 'b', 18)}  ->  {winner_label(r, 20)}",
                fontsize=10,
                va="center",
                ha="left",
                bbox={"boxstyle": "round,pad=0.25", "facecolor": "#fffde7", "edgecolor": "#666"},
            )
    if champ_rows:
        c = champ_rows[0]
        summary_ax.text(
            0.62,
            0.50,
            f"CHAMPION\n{winner_label(c, 24)}",
            fontsize=14,
            va="center",
            ha="center",
            fontweight="bold",
            bbox={"boxstyle": "round,pad=0.35", "facecolor": "#ffecb3", "edgecolor": "#f57c00"},
        )

    fig.suptitle(f"March Madness {year} — Simulation Bracket", fontsize=18, fontweight="bold", y=0.995)
    plt.tight_layout(rect=[0, 0, 1, 0.97])
    plt.savefig(output_path, dpi=140, bbox_inches="tight")
    plt.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Visualize bracket simulation results")
    parser.add_argument("--input", "-i", type=Path, required=True, help="Simulation results CSV")
    parser.add_argument("--output", "-o", type=Path, required=True, help="Output path (.png or .txt)")
    parser.add_argument("--simulation-id", type=int, default=0, help="Which simulation to visualize")
    parser.add_argument(
        "--format",
        choices=["auto", "image", "text"],
        default="auto",
        help="Output format (auto = infer from --output extension)",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Error: input file not found: {args.input}")
        return 1

    rows = load_simulation_rows(args.input, args.simulation_id)
    if not rows:
        print(f"Error: no rows found for simulation_id={args.simulation_id}")
        return 1

    year = int(rows[0].get("year", 0))

    fmt = args.format
    if fmt == "auto":
        ext = args.output.suffix.lower()
        fmt = "image" if ext in (".png", ".jpg", ".jpeg", ".pdf", ".svg") else "text"

    args.output.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "text":
        text = render_text(rows, year)
        args.output.write_text(text, encoding="utf-8")
        print(f"Wrote text bracket to {args.output}")
    else:
        render_image(rows, year, args.output)
        print(f"Wrote image bracket to {args.output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

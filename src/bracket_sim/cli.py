from __future__ import annotations

import argparse
import csv
from pathlib import Path

from bracket_sim.historical import ProbabilityConfig, load_historical_probabilities
from bracket_sim.io import BracketInputs, load_inputs
from bracket_sim.simulate import simulate_bracket


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="March Madness bracket simulator (Monte Carlo)")
    p.add_argument("--year", type=int, required=True, help="Tournament year to simulate")
    p.add_argument("--bracket-structure", type=Path, required=True, help="Per-team bracket structure CSV")
    p.add_argument("--round64-probs", type=Path, required=True, help="Round-of-64 win probabilities CSV")
    p.add_argument("--sims", type=int, default=1000, help="Number of Monte Carlo simulations")
    p.add_argument("--alpha", type=float, default=0.7, help="Weight of recent years in historical probability blend")
    p.add_argument("--recent-years", type=int, default=5, help="Number of most-recent years to weight by alpha")
    p.add_argument(
        "--history-year-start",
        type=int,
        default=1985,
        help="Earliest historical year to include (inclusive)",
    )
    p.add_argument(
        "--history-year-end",
        type=int,
        default=None,
        help="Latest historical year to include (inclusive). Defaults to max available.",
    )
    p.add_argument("--cache-dir", type=Path, default=Path(".cache/bracket_sim"), help="Probability cache directory")
    p.add_argument(
        "--out",
        type=Path,
        default=Path("sim_results/sim_results.csv"),
        help="Output CSV path (default: sim_results/sim_results.csv)",
    )
    p.add_argument("--seed", type=int, default=0, help="RNG seed for reproducibility")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)

    bracket_inputs: BracketInputs = load_inputs(
        year=args.year,
        bracket_structure_csv=args.bracket_structure,
        round64_probs_csv=args.round64_probs,
    )

    prob_cfg = ProbabilityConfig(
        alpha=args.alpha,
        recent_years=args.recent_years,
        year_start=args.history_year_start,
        year_end=args.history_year_end,
    )
    hist_probs = load_historical_probabilities(prob_cfg, cache_dir=args.cache_dir)

    # Ensure output parent exists
    args.out.parent.mkdir(parents=True, exist_ok=True)

    rows = simulate_bracket(
        year=bracket_inputs.year,
        bracket=bracket_inputs.bracket,
        round64_probs=bracket_inputs.round64_probs,
        hist_probs=hist_probs,
        sims=args.sims,
        rng_seed=args.seed,
    )

    fieldnames = rows[0].keys() if rows else [
        "simulation_id",
        "year",
        "stage",
        "round_of",
        "region",
        "game_id",
        "seed_a",
        "seed_b",
        "team_a_id",
        "team_b_id",
        "team_a_name",
        "team_b_name",
        "winner_seed",
        "winner_team_id",
        "winner_team_name",
    ]
    with args.out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# March Madness Bracket Simulator

This is a simple Monte Carlo bracket simulator for a single tournament year.

## Usage

Install (editable) and run:

```bash
pip install -e . \
  && bracket-sim \
  --year 2026 \
  --bracket-structure ./examples/bracket_structure_example_2026.csv \
  --round64-probs ./examples/round64_probs_example_2026.csv \
  --sims 1000 \
  --alpha 0.7 \
  --recent-years 5
```

By default, results are written to **`sim_results/sim_results.csv`**. Override with `--out path/to/file.csv`.

### Visualize a run

```bash
python scripts/visualize_bracket.py \
  --input sim_results/sim_results_1.csv \
  --output sim_results/bracket.png
```

## CSV inputs

### Bracket structure CSV (per-team)

Expected columns:
- `year` (int)
- `region` (`East`, `West`, `South`, `Midwest`)
- `seed` (int `1..16`)
- `team_id` (string or int)
- `team_name` (string)
- `division` (optional; ignored)

Each `(region, seed)` pair must exist exactly once for the configured `--year`.

### Round-of-64 probabilities CSV

Expected columns:
- `game_id` (string)
- `p_team_a_win` (float `0..1`)

`game_id` should use this deterministic format:
`{year}-{region}-R64-{seed_a}v{seed_b}`

Where the standard slot-A seed pairings for R64 are:
`1 vs 16`, `8 vs 9`, `5 vs 12`, `4 vs 13`, `6 vs 11`, `3 vs 14`, `7 vs 10`, `2 vs 15`

If a matchup `game_id` is missing, the simulator will fall back to historical probabilities.

## Output

Simulation CSVs and bracket images/text are written under **`sim_results/`** by convention (see `sim_results/README.md`). The output CSV contains one row per simulated game, per `simulation_id`.

## Example CSVs

See:
- `examples/bracket_structure_example_2026.csv`
- `examples/round64_probs_example_2026.csv`

These files match the expected columns and the deterministic Round-of-64 `game_id` format used by the simulator.


# Simulation outputs

This folder holds **generated** artifacts from running the simulator and visualization script:

- `sim_results.csv` (default from `bracket-sim --out`, or any name you pass)
- `bracket.png` / `bracket.txt` from `scripts/visualize_bracket.py`
- Other ad-hoc test runs (e.g. `sim_results_1.csv`)

**Inputs** stay in `examples/` (or your own paths). Only outputs live here.

Git ignores most files in this directory so large CSVs and images are not committed by default; this `README.md` is tracked.

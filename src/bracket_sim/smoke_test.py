from __future__ import annotations

from dataclasses import dataclass

from bracket_sim.bracket_tree import R64_SEED_PAIRINGS, make_round64_game_id
from bracket_sim.io import REGIONS, TeamSlot
from bracket_sim.simulate import simulate_bracket


@dataclass(frozen=True)
class DummyHist:
    """
    Lightweight historical-probabilities stand-in for smoke testing.
    Ensures probabilities are always in-bounds and directional.
    """

    def get(self, *, round_of: int, seed_a: int, seed_b: int) -> float:
        # A simple directional heuristic: lower seed => higher win probability.
        # seed_b - seed_a ranges -15..15 so p stays in [0.125, 0.875].
        return 0.5 + (seed_b - seed_a) / 40.0


def main() -> int:
    year = 2026
    sims = 100
    rng_seed = 123

    bracket: dict[str, dict[int, TeamSlot]] = {r: {} for r in REGIONS}
    for region in REGIONS:
        for seed in range(1, 17):
            team_id = f"{region[:1]}-{seed}"
            bracket[region][seed] = TeamSlot(team_id=team_id, team_name=None)

    # Provide probabilities for all R64 games.
    round64_probs: dict[str, float] = {}
    for region in REGIONS:
        for seed_a, seed_b in R64_SEED_PAIRINGS:
            game_id = make_round64_game_id(year, region, seed_a, seed_b)
            round64_probs[game_id] = 0.6

    rows = simulate_bracket(
        year=year,
        bracket=bracket,
        round64_probs=round64_probs,
        hist_probs=DummyHist(),
        sims=sims,
        rng_seed=rng_seed,
    )

    expected_rows = sims * 63
    assert len(rows) == expected_rows, f"Expected {expected_rows} rows, got {len(rows)}"

    for r in rows:
        assert r["winner_team_id"] in {r["team_a_id"], r["team_b_id"]}, "Winner team id must be one side"
        if r["winner_team_id"] == r["team_a_id"]:
            assert r["winner_seed"] == r["seed_a"], "If winner is team_a, winner_seed must be seed_a"
        else:
            assert r["winner_seed"] == r["seed_b"], "If winner is team_b, winner_seed must be seed_b"
        assert 0.0 <= r["winner_seed"] <= 16

    print(f"Smoke test passed: {len(rows)} rows ({sims} sims).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


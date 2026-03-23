from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from bracket_sim.bracket_tree import R64_SEED_PAIRINGS, round_of_to_stage_name, make_round64_game_id
from bracket_sim.historical import HistoricalSeedProbabilities


@dataclass(frozen=True)
class TeamResult:
    seed: int
    team_id: str
    team_name: str | None = None


def _make_game_id(year: int, *, region: str, round_of: int, game_index: int, seed_a: int, seed_b: int) -> str:
    if round_of == 64:
        return make_round64_game_id(year, region=region, seed_a=seed_a, seed_b=seed_b)
    # Generic identifier for non-R64 games (deterministic given observed seeds for that simulation).
    return f"{year}-{region}-R{round_of}-G{game_index}-S{seed_a}v{seed_b}"


def _simulate_game(*, rng: random.Random, p: float, team_a: TeamResult, team_b: TeamResult) -> TeamResult:
    # Side A wins with probability p.
    if rng.random() < p:
        return team_a
    return team_b


def simulate_bracket(
    *,
    year: int,
    bracket: dict[str, dict[int, Any]],  # region -> seed -> TeamSlot
    round64_probs: dict[str, float],
    hist_probs: HistoricalSeedProbabilities,
    sims: int,
    rng_seed: int,
) -> list[dict[str, object]]:
    rng = random.Random(rng_seed)
    # Separate RNG streams per simulation to reduce cross-correlation
    base_seed = rng.randint(0, 2**31 - 1)

    regions = ["East", "West", "South", "Midwest"]

    # Map regional game graph positions.
    r64_to_r32 = [(0, 1), (2, 3), (4, 5), (6, 7)]
    r32_to_s16 = [(0, 1), (2, 3)]
    s16_to_e8 = [(0, 1)]

    rows: list[dict[str, object]] = []

    for sim_id in range(sims):
        sim_rng = random.Random(base_seed + sim_id)

        elite8_winners: dict[str, TeamResult] = {}

        # ---- Simulate each region independently ----
        for region in regions:
            # winners_by_round[(round_of, game_index)] = TeamResult
            winners_by_round: dict[tuple[int, int], TeamResult] = {}

            # R64
            r64_winners: list[TeamResult] = [None] * len(R64_SEED_PAIRINGS)  # type: ignore[list-item]
            for game_index, (seed_a, seed_b) in enumerate(R64_SEED_PAIRINGS):
                team_a = bracket[region][seed_a]
                team_b = bracket[region][seed_b]
                team_a_res = TeamResult(seed=seed_a, team_id=team_a.team_id, team_name=team_a.team_name)
                team_b_res = TeamResult(seed=seed_b, team_id=team_b.team_id, team_name=team_b.team_name)

                game_id = make_round64_game_id(year, region, seed_a, seed_b)
                if game_id in round64_probs:
                    p = float(round64_probs[game_id])
                else:
                    p = hist_probs.get(round_of=64, seed_a=seed_a, seed_b=seed_b)

                winner = _simulate_game(rng=sim_rng, p=p, team_a=team_a_res, team_b=team_b_res)
                winners_by_round[(64, game_index)] = winner
                r64_winners[game_index] = winner

                rows.append(
                    {
                        "simulation_id": sim_id,
                        "year": year,
                        "stage": round_of_to_stage_name(64),
                        "round_of": 64,
                        "region": region,
                        "game_id": game_id,
                        "seed_a": seed_a,
                        "seed_b": seed_b,
                        "team_a_id": team_a_res.team_id,
                        "team_b_id": team_b_res.team_id,
                        "team_a_name": team_a_res.team_name or "",
                        "team_b_name": team_b_res.team_name or "",
                        "winner_seed": winner.seed,
                        "winner_team_id": winner.team_id,
                        "winner_team_name": winner.team_name or "",
                    }
                )

            # R32
            r32_winners: list[TeamResult] = [None] * len(r64_to_r32)  # type: ignore[list-item]
            for game_index, (src_a, src_b) in enumerate(r64_to_r32):
                left = winners_by_round[(64, src_a)]
                right = winners_by_round[(64, src_b)]
                p = hist_probs.get(round_of=32, seed_a=left.seed, seed_b=right.seed)
                winner = _simulate_game(rng=sim_rng, p=p, team_a=left, team_b=right)
                winners_by_round[(32, game_index)] = winner
                r32_winners[game_index] = winner

                game_id = _make_game_id(
                    year,
                    region=region,
                    round_of=32,
                    game_index=game_index,
                    seed_a=left.seed,
                    seed_b=right.seed,
                )
                rows.append(
                    {
                        "simulation_id": sim_id,
                        "year": year,
                        "stage": round_of_to_stage_name(32),
                        "round_of": 32,
                        "region": region,
                        "game_id": game_id,
                        "seed_a": left.seed,
                        "seed_b": right.seed,
                        "team_a_id": left.team_id,
                        "team_b_id": right.team_id,
                        "team_a_name": left.team_name or "",
                        "team_b_name": right.team_name or "",
                        "winner_seed": winner.seed,
                        "winner_team_id": winner.team_id,
                        "winner_team_name": winner.team_name or "",
                    }
                )

            # S16
            s16_winners: list[TeamResult] = [None] * len(r32_to_s16)  # type: ignore[list-item]
            for game_index, (src_a, src_b) in enumerate(r32_to_s16):
                left = winners_by_round[(32, src_a)]
                right = winners_by_round[(32, src_b)]
                p = hist_probs.get(round_of=16, seed_a=left.seed, seed_b=right.seed)
                winner = _simulate_game(rng=sim_rng, p=p, team_a=left, team_b=right)
                winners_by_round[(16, game_index)] = winner
                s16_winners[game_index] = winner

                game_id = _make_game_id(
                    year,
                    region=region,
                    round_of=16,
                    game_index=game_index,
                    seed_a=left.seed,
                    seed_b=right.seed,
                )
                rows.append(
                    {
                        "simulation_id": sim_id,
                        "year": year,
                        "stage": round_of_to_stage_name(16),
                        "round_of": 16,
                        "region": region,
                        "game_id": game_id,
                        "seed_a": left.seed,
                        "seed_b": right.seed,
                        "team_a_id": left.team_id,
                        "team_b_id": right.team_id,
                        "team_a_name": left.team_name or "",
                        "team_b_name": right.team_name or "",
                        "winner_seed": winner.seed,
                        "winner_team_id": winner.team_id,
                        "winner_team_name": winner.team_name or "",
                    }
                )

            # E8
            for game_index, (src_a, src_b) in enumerate(s16_to_e8):
                left = winners_by_round[(16, src_a)]
                right = winners_by_round[(16, src_b)]
                p = hist_probs.get(round_of=8, seed_a=left.seed, seed_b=right.seed)
                winner = _simulate_game(rng=sim_rng, p=p, team_a=left, team_b=right)
                winners_by_round[(8, game_index)] = winner

                game_id = _make_game_id(
                    year,
                    region=region,
                    round_of=8,
                    game_index=game_index,
                    seed_a=left.seed,
                    seed_b=right.seed,
                )
                rows.append(
                    {
                        "simulation_id": sim_id,
                        "year": year,
                        "stage": round_of_to_stage_name(8),
                        "round_of": 8,
                        "region": region,
                        "game_id": game_id,
                        "seed_a": left.seed,
                        "seed_b": right.seed,
                        "team_a_id": left.team_id,
                        "team_b_id": right.team_id,
                        "team_a_name": left.team_name or "",
                        "team_b_name": right.team_name or "",
                        "winner_seed": winner.seed,
                        "winner_team_id": winner.team_id,
                        "winner_team_name": winner.team_name or "",
                    }
                )

                # E8 has only one game per region
                elite8_winners[region] = winner

        # ---- Final Four ----
        semi1_a = elite8_winners["East"]
        semi1_b = elite8_winners["West"]
        p = hist_probs.get(round_of=4, seed_a=semi1_a.seed, seed_b=semi1_b.seed)
        semi1_winner = _simulate_game(rng=sim_rng, p=p, team_a=semi1_a, team_b=semi1_b)
        semi1_game_id = _make_game_id(year, region="FinalFour", round_of=4, game_index=0, seed_a=semi1_a.seed, seed_b=semi1_b.seed)
        rows.append(
            {
                "simulation_id": sim_id,
                "year": year,
                "stage": round_of_to_stage_name(4),
                "round_of": 4,
                "region": "FinalFour",
                "game_id": semi1_game_id,
                "seed_a": semi1_a.seed,
                "seed_b": semi1_b.seed,
                "team_a_id": semi1_a.team_id,
                "team_b_id": semi1_b.team_id,
                "team_a_name": semi1_a.team_name or "",
                "team_b_name": semi1_b.team_name or "",
                "winner_seed": semi1_winner.seed,
                "winner_team_id": semi1_winner.team_id,
                "winner_team_name": semi1_winner.team_name or "",
            }
        )

        semi2_a = elite8_winners["Midwest"]
        semi2_b = elite8_winners["South"]
        p = hist_probs.get(round_of=4, seed_a=semi2_a.seed, seed_b=semi2_b.seed)
        semi2_winner = _simulate_game(rng=sim_rng, p=p, team_a=semi2_a, team_b=semi2_b)
        semi2_game_id = _make_game_id(year, region="FinalFour", round_of=4, game_index=1, seed_a=semi2_a.seed, seed_b=semi2_b.seed)
        rows.append(
            {
                "simulation_id": sim_id,
                "year": year,
                "stage": round_of_to_stage_name(4),
                "round_of": 4,
                "region": "FinalFour",
                "game_id": semi2_game_id,
                "seed_a": semi2_a.seed,
                "seed_b": semi2_b.seed,
                "team_a_id": semi2_a.team_id,
                "team_b_id": semi2_b.team_id,
                "team_a_name": semi2_a.team_name or "",
                "team_b_name": semi2_b.team_name or "",
                "winner_seed": semi2_winner.seed,
                "winner_team_id": semi2_winner.team_id,
                "winner_team_name": semi2_winner.team_name or "",
            }
        )

        # Championship
        champ_a = semi1_winner
        champ_b = semi2_winner
        p = hist_probs.get(round_of=2, seed_a=champ_a.seed, seed_b=champ_b.seed)
        champ_winner = _simulate_game(rng=sim_rng, p=p, team_a=champ_a, team_b=champ_b)
        champ_game_id = _make_game_id(
            year,
            region="Champ",
            round_of=2,
            game_index=0,
            seed_a=champ_a.seed,
            seed_b=champ_b.seed,
        )
        rows.append(
            {
                "simulation_id": sim_id,
                "year": year,
                "stage": round_of_to_stage_name(2),
                "round_of": 2,
                "region": "Champ",
                "game_id": champ_game_id,
                "seed_a": champ_a.seed,
                "seed_b": champ_b.seed,
                "team_a_id": champ_a.team_id,
                "team_b_id": champ_b.team_id,
                "team_a_name": champ_a.team_name or "",
                "team_b_name": champ_b.team_name or "",
                "winner_seed": champ_winner.seed,
                "winner_team_id": champ_winner.team_id,
                "winner_team_name": champ_winner.team_name or "",
            }
        )

    return rows


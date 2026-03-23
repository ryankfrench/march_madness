from __future__ import annotations

import hashlib
import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ProbabilityConfig:
    alpha: float
    recent_years: int
    year_start: int
    year_end: int | None = None


class HistoricalSeedProbabilities:
    """
    Directional win probability model:
      p(round_of, seed_a, seed_b) = P(side A wins)
    """

    def __init__(
        self,
        *,
        round_probs: dict[str, dict[int, dict[int, float]]],
        any_round_probs: dict[int, dict[int, float]],
    ) -> None:
        self._round_probs = round_probs
        self._any_round_probs = any_round_probs

    def get(self, *, round_of: int, seed_a: int, seed_b: int) -> float:
        # Round-specific first
        r_key = str(round_of)
        round_layer = self._round_probs.get(r_key)
        if round_layer is not None:
            a_layer = round_layer.get(seed_a) or round_layer.get(str(seed_a))
            if a_layer is not None and seed_b in a_layer:
                return float(a_layer[seed_b])
            if a_layer is not None and str(seed_b) in a_layer:
                return float(a_layer[str(seed_b)])

        # Fallback to any-round matchup
        a_layer_any = self._any_round_probs.get(seed_a) or self._any_round_probs.get(str(seed_a))
        if a_layer_any is not None and seed_b in a_layer_any:
            return float(a_layer_any[seed_b])
        if a_layer_any is not None and str(seed_b) in a_layer_any:
            return float(a_layer_any[str(seed_b)])

        # Final fallback: coin flip
        return 0.5


def _json_get(url: str) -> Any:
    with urllib.request.urlopen(url) as resp:
        data = resp.read()
    return json.loads(data)


def _fetch_danvk_year_json(year: int) -> dict[str, Any] | None:
    url = f"https://raw.githubusercontent.com/danvk/march-madness-data/master/data/{year}.json"
    try:
        with urllib.request.urlopen(url) as resp:
            data = resp.read()
        return json.loads(data)
    except urllib.error.HTTPError:
        return None


def _available_danvk_years() -> list[int]:
    api_url = "https://api.github.com/repos/danvk/march-madness-data/contents/data"
    data = _json_get(api_url)
    years: list[int] = []
    for entry in data:
        name = entry.get("name") or ""
        if name.endswith(".json"):
            try:
                years.append(int(name[:-5]))
            except ValueError:
                pass
    return sorted(set(years))


def _iter_games(danvk_bracket: dict[str, Any]):
    # Reproduces danvk/utils.py.all_games(bracket)
    for region in danvk_bracket.get("regions", []):
        for rnd in region:
            for game in rnd:
                yield game
    for rnd in danvk_bracket.get("finalfour", []):
        for game in rnd:
            yield game


def _update_win_stats(
    *,
    win_layer: dict[int, dict[int, int]],
    game_layer: dict[int, dict[int, int]],
    round_of: int,
    seed_a: int,
    seed_b: int,
    score_a: int,
    score_b: int,
) -> None:
    if seed_a not in win_layer:
        win_layer[seed_a] = {}
        game_layer[seed_a] = {}

    wins_for_a_b = win_layer[seed_a]
    games_for_a_b = game_layer[seed_a]
    wins_for_a_b[seed_b] = wins_for_a_b.get(seed_b, 0) + (1 if score_a > score_b else 0)
    games_for_a_b[seed_b] = games_for_a_b.get(seed_b, 0) + 1


def _weighted_probability(
    *,
    alpha: float,
    wins_recent: dict[int, dict[int, int]],
    games_recent: dict[int, dict[int, int]],
    wins_old: dict[int, dict[int, int]],
    games_old: dict[int, dict[int, int]],
    default: float = 0.5,
) -> dict[int, dict[int, float]]:
    # Union of all seed_a/seed_b observed
    seed_a_keys = set(wins_recent.keys()) | set(wins_old.keys())
    out: dict[int, dict[int, float]] = {}

    for seed_a in seed_a_keys:
        seed_b_keys = set()
        if seed_a in games_recent:
            seed_b_keys |= set(games_recent[seed_a].keys())
        if seed_a in games_old:
            seed_b_keys |= set(games_old[seed_a].keys())

        if not seed_b_keys:
            continue

        out[seed_a] = {}
        for seed_b in seed_b_keys:
            r_games = games_recent.get(seed_a, {}).get(seed_b, 0)
            o_games = games_old.get(seed_a, {}).get(seed_b, 0)
            if r_games > 0:
                p_recent = wins_recent.get(seed_a, {}).get(seed_b, 0) / r_games
            else:
                p_recent = 0.0
            if o_games > 0:
                p_old = wins_old.get(seed_a, {}).get(seed_b, 0) / o_games
            else:
                p_old = 0.0

            if r_games > 0 and o_games > 0:
                out[seed_a][seed_b] = alpha * p_recent + (1.0 - alpha) * p_old
            elif r_games > 0:
                out[seed_a][seed_b] = p_recent
            elif o_games > 0:
                out[seed_a][seed_b] = p_old
            else:
                out[seed_a][seed_b] = default

    return out


def load_historical_probabilities(cfg: ProbabilityConfig, *, cache_dir: Path) -> HistoricalSeedProbabilities:
    if not (0.0 <= cfg.alpha <= 1.0):
        raise ValueError(f"alpha must be in [0,1], got {cfg.alpha}")
    if cfg.recent_years <= 0:
        raise ValueError(f"recent_years must be > 0, got {cfg.recent_years}")

    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)

    years_available = _available_danvk_years()
    year_end_effective = cfg.year_end if cfg.year_end is not None else max(years_available)
    years = [y for y in years_available if cfg.year_start <= y <= year_end_effective]
    if not years:
        raise ValueError(
            f"No danvk historical years found in range [{cfg.year_start}, {year_end_effective}]. "
            f"Available years include: {years_available[:5]}...{years_available[-5:]}"
        )

    years_sorted = sorted(years)
    recent_years = set(years_sorted[-cfg.recent_years :])

    # Cache key
    cache_key = {
        "alpha": cfg.alpha,
        "recent_years": cfg.recent_years,
        "year_start": cfg.year_start,
        "year_end": year_end_effective,
        "years_count": len(years_sorted),
    }
    cache_hash = hashlib.sha256(json.dumps(cache_key, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    cache_path = cache_dir / f"seed_probs_{cache_hash}.json"

    if cache_path.exists():
        with cache_path.open("r") as f:
            payload = json.load(f)
        return HistoricalSeedProbabilities(
            round_probs=payload["round_probs"],
            any_round_probs=payload["any_round_probs"],
        )

    # round_of -> seed_a -> seed_b -> stats
    round_wins_recent: dict[int, dict[int, dict[int, int]]] = {}
    round_games_recent: dict[int, dict[int, dict[int, int]]] = {}
    round_wins_old: dict[int, dict[int, dict[int, int]]] = {}
    round_games_old: dict[int, dict[int, dict[int, int]]] = {}

    any_wins_recent: dict[int, dict[int, int]] = {}
    any_games_recent: dict[int, dict[int, int]] = {}
    any_wins_old: dict[int, dict[int, int]] = {}
    any_games_old: dict[int, dict[int, int]] = {}

    for year in years_sorted:
        danvk_bracket = _fetch_danvk_year_json(year)
        if danvk_bracket is None:
            continue

        is_recent = year in recent_years

        for game in _iter_games(danvk_bracket):
            if not isinstance(game, list) or len(game) != 2:
                continue
            team_a = game[0]
            team_b = game[1]
            seed_a = int(team_a["seed"])
            seed_b = int(team_b["seed"])
            score_a = int(team_a["score"])
            score_b = int(team_b["score"])
            round_of = int(team_a["round_of"])  # both teams should share this

            if round_of not in round_wins_recent:
                round_wins_recent[round_of] = {}
                round_games_recent[round_of] = {}
                round_wins_old[round_of] = {}
                round_games_old[round_of] = {}

            if is_recent:
                _update_win_stats(
                    win_layer=round_wins_recent[round_of],
                    game_layer=round_games_recent[round_of],
                    round_of=round_of,
                    seed_a=seed_a,
                    seed_b=seed_b,
                    score_a=score_a,
                    score_b=score_b,
                )
                _update_win_stats(
                    win_layer=any_wins_recent,
                    game_layer=any_games_recent,
                    round_of=round_of,
                    seed_a=seed_a,
                    seed_b=seed_b,
                    score_a=score_a,
                    score_b=score_b,
                )
            else:
                _update_win_stats(
                    win_layer=round_wins_old[round_of],
                    game_layer=round_games_old[round_of],
                    round_of=round_of,
                    seed_a=seed_a,
                    seed_b=seed_b,
                    score_a=score_a,
                    score_b=score_b,
                )
                _update_win_stats(
                    win_layer=any_wins_old,
                    game_layer=any_games_old,
                    round_of=round_of,
                    seed_a=seed_a,
                    seed_b=seed_b,
                    score_a=score_a,
                    score_b=score_b,
                )

    # Convert stats -> probabilities
    round_probs_out: dict[str, dict[int, dict[int, float]]] = {}
    for round_of in set(round_wins_recent.keys()) | set(round_wins_old.keys()):
        p_layer = _weighted_probability(
            alpha=cfg.alpha,
            wins_recent=round_wins_recent.get(round_of, {}),
            games_recent=round_games_recent.get(round_of, {}),
            wins_old=round_wins_old.get(round_of, {}),
            games_old=round_games_old.get(round_of, {}),
        )
        round_probs_out[str(round_of)] = p_layer

    any_round_probs_out = _weighted_probability(
        alpha=cfg.alpha,
        wins_recent=any_wins_recent,
        games_recent=any_games_recent,
        wins_old=any_wins_old,
        games_old=any_games_old,
    )

    payload = {
        "round_probs": round_probs_out,
        "any_round_probs": any_round_probs_out,
        "meta": {
            "alpha": cfg.alpha,
            "recent_years": cfg.recent_years,
            "year_start": cfg.year_start,
            "year_end": year_end_effective,
            "recent_years_set": sorted(recent_years),
        },
    }
    with cache_path.open("w") as f:
        json.dump(payload, f)

    return HistoricalSeedProbabilities(round_probs=round_probs_out, any_round_probs=any_round_probs_out)


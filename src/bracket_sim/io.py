from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any


REGIONS = ("East", "West", "South", "Midwest")


def _require_columns(fieldnames: list[str], required: set[str], csv_path: Path) -> None:
    missing = sorted(required - set(fieldnames))
    if missing:
        raise ValueError(f"{csv_path}: missing required column(s): {missing}. Found: {fieldnames}")


def _clean_str(v: Any) -> str:
    if v is None:
        return ""
    return str(v).strip()


@dataclass(frozen=True)
class TeamSlot:
    team_id: str
    team_name: str | None = None


@dataclass(frozen=True)
class BracketInputs:
    year: int
    bracket: dict[str, dict[int, TeamSlot]]  # region -> seed -> slot
    round64_probs: dict[str, float]  # game_id -> p_team_a_win


def load_inputs(*, year: int, bracket_structure_csv: Path, round64_probs_csv: Path) -> BracketInputs:
    bracket_structure_csv = Path(bracket_structure_csv)
    round64_probs_csv = Path(round64_probs_csv)

    if not bracket_structure_csv.exists():
        raise FileNotFoundError(bracket_structure_csv)
    if not round64_probs_csv.exists():
        raise FileNotFoundError(round64_probs_csv)

    bracket: dict[str, dict[int, TeamSlot]] = {r: {} for r in REGIONS}

    # ---- Bracket structure ----
    with bracket_structure_csv.open("r", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"{bracket_structure_csv}: missing header row")

        required = {"year", "region", "seed", "team_id"}
        _require_columns(reader.fieldnames, required, bracket_structure_csv)

        for row in reader:
            row_year = int(_clean_str(row.get("year")))
            if row_year != year:
                continue

            region = _clean_str(row.get("region"))
            if region not in REGIONS:
                raise ValueError(f"{bracket_structure_csv}: invalid region '{region}'. Must be one of {REGIONS}")

            seed_raw = _clean_str(row.get("seed"))
            seed = int(seed_raw)
            if not (1 <= seed <= 16):
                raise ValueError(f"{bracket_structure_csv}: seed out of range 1..16: {seed}")

            team_id = _clean_str(row.get("team_id"))
            if team_id == "":
                raise ValueError(f"{bracket_structure_csv}: empty team_id for region={region} seed={seed}")

            team_name = row.get("team_name")
            team_name_clean = _clean_str(team_name) if team_name is not None else None
            if team_name_clean == "":
                team_name_clean = None

            if seed in bracket[region]:
                raise ValueError(
                    f"{bracket_structure_csv}: duplicate slot for year={year} region={region} seed={seed}"
                )

            bracket[region][seed] = TeamSlot(team_id=team_id, team_name=team_name_clean)

    # Ensure complete R64 slots for all regions
    for region in REGIONS:
        if len(bracket[region]) != 16:
            missing = [s for s in range(1, 17) if s not in bracket[region]]
            raise ValueError(f"{bracket_structure_csv}: region {region} for year={year} missing seed(s): {missing}")

    # ---- Round-of-64 probabilities ----
    with round64_probs_csv.open("r", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"{round64_probs_csv}: missing header row")

        required = {"game_id", "p_team_a_win"}
        _require_columns(reader.fieldnames, required, round64_probs_csv)

        round64_probs: dict[str, float] = {}
        for row in reader:
            game_id = _clean_str(row.get("game_id"))
            if game_id == "":
                raise ValueError(f"{round64_probs_csv}: empty game_id")

            p_raw = _clean_str(row.get("p_team_a_win"))
            p = float(p_raw)
            if not (0.0 <= p <= 1.0):
                raise ValueError(f"{round64_probs_csv}: p_team_a_win out of range 0..1: {p} for game_id={game_id}")

            # If duplicates exist, treat as error to avoid silent overrides
            if game_id in round64_probs:
                raise ValueError(f"{round64_probs_csv}: duplicate row for game_id={game_id}")

            round64_probs[game_id] = p

    return BracketInputs(year=year, bracket=bracket, round64_probs=round64_probs)


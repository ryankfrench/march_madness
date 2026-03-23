from __future__ import annotations

from dataclasses import dataclass

from bracket_sim.io import REGIONS, TeamSlot


# The deterministic slot-A/B seed pairings for Round-of-64 (per region).
# Slot A side is the *first* seed in each tuple and matches the README convention.
R64_SEED_PAIRINGS: list[tuple[int, int]] = [
    (1, 16),
    (8, 9),
    (5, 12),
    (4, 13),
    (6, 11),
    (3, 14),
    (7, 10),
    (2, 15),
]

# Round indices are based on standard NCAA bracket layout.
R32_SOURCES: list[tuple[int, int]] = [
    (0, 1),  # winners of R64[0] and R64[1]
    (2, 3),
    (4, 5),
    (6, 7),
]

S16_SOURCES: list[tuple[int, int]] = [
    (0, 1),  # winners of R32[0] and R32[1]
    (2, 3),
]

E8_SOURCES: list[tuple[int, int]] = [
    (0, 1),  # winners of S16[0] and S16[1]
]


def make_round64_game_id(year: int, region: str, seed_a: int, seed_b: int) -> str:
    return f"{year}-{region}-R64-{seed_a}v{seed_b}"


def round_of_to_stage_name(round_of: int) -> str:
    if round_of == 64:
        return "R64"
    if round_of == 32:
        return "R32"
    if round_of == 16:
        return "S16"
    if round_of == 8:
        return "E8"
    if round_of == 4:
        return "F4"
    if round_of == 2:
        return "Champ"
    raise ValueError(f"Unsupported round_of: {round_of}")


@dataclass(frozen=True)
class SlotParticipant:
    region: str
    seed: int

    def to_team(self, bracket: dict[str, dict[int, TeamSlot]]) -> TeamSlot:
        return bracket[self.region][self.seed]


@dataclass(frozen=True)
class WinnerParticipant:
    round_of: int
    game_index: int
    region: str | None = None


Participant = SlotParticipant | WinnerParticipant


@dataclass(frozen=True)
class GameDef:
    round_of: int
    game_index: int
    stage: str
    region: str  # region for regional games; for F4/Champ we can use a synthetic name
    side_a: Participant
    side_b: Participant


def build_region_game_defs(region: str) -> list[GameDef]:
    if region not in REGIONS:
        raise ValueError(f"Invalid region: {region}")

    defs: list[GameDef] = []

    # R64 games
    for i, (seed_a, seed_b) in enumerate(R64_SEED_PAIRINGS):
        defs.append(
            GameDef(
                round_of=64,
                game_index=i,
                stage=round_of_to_stage_name(64),
                region=region,
                side_a=SlotParticipant(region=region, seed=seed_a),
                side_b=SlotParticipant(region=region, seed=seed_b),
            )
        )

    # R32 games
    for i, (src_a, src_b) in enumerate(R32_SOURCES):
        defs.append(
            GameDef(
                round_of=32,
                game_index=i,
                stage=round_of_to_stage_name(32),
                region=region,
                side_a=WinnerParticipant(round_of=64, game_index=src_a),
                side_b=WinnerParticipant(round_of=64, game_index=src_b),
            )
        )

    # S16 games
    for i, (src_a, src_b) in enumerate(S16_SOURCES):
        defs.append(
            GameDef(
                round_of=16,
                game_index=i,
                stage=round_of_to_stage_name(16),
                region=region,
                side_a=WinnerParticipant(round_of=32, game_index=src_a),
                side_b=WinnerParticipant(round_of=32, game_index=src_b),
            )
        )

    # E8 games
    for i, (src_a, src_b) in enumerate(E8_SOURCES):
        defs.append(
            GameDef(
                round_of=8,
                game_index=i,
                stage=round_of_to_stage_name(8),
                region=region,
                side_a=WinnerParticipant(round_of=16, game_index=src_a),
                side_b=WinnerParticipant(round_of=16, game_index=src_b),
            )
        )

    return defs


@dataclass(frozen=True)
class FinalFourDefs:
    # Semifinals and championship defs define how region winners map into round_of=4 and round_of=2 games.
    semifinal_1: GameDef  # East vs West
    semifinal_2: GameDef  # Midwest vs South
    championship: GameDef  # winner of semis


def build_final_four_defs(*, year: int) -> FinalFourDefs:
    # For final four, we create "synthetic regions" to label output consistently.
    # Semifinal game_index is 0/1 and is fixed.
    semi1 = GameDef(
        round_of=4,
        game_index=0,
        stage=round_of_to_stage_name(4),
        region="FinalFour",
        side_a=WinnerParticipant(round_of=8, game_index=0, region="East"),
        side_b=WinnerParticipant(round_of=8, game_index=0, region="West"),
    )
    semi2 = GameDef(
        round_of=4,
        game_index=1,
        stage=round_of_to_stage_name(4),
        region="FinalFour",
        side_a=WinnerParticipant(round_of=8, game_index=0, region="Midwest"),
        side_b=WinnerParticipant(round_of=8, game_index=0, region="South"),
    )
    champ = GameDef(
        round_of=2,
        game_index=0,
        stage=round_of_to_stage_name(2),
        region="Championship",
        side_a=WinnerParticipant(round_of=4, game_index=0),
        side_b=WinnerParticipant(round_of=4, game_index=1),
    )

    # The winner participant refs for semis use (round_of=8, game_index=0) for both sides;
    # the simulator will disambiguate using region winners in evaluation.
    return FinalFourDefs(semifinal_1=semi1, semifinal_2=semi2, championship=champ)


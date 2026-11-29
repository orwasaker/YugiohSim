"""Player-scoped data passed into the strategy."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Card:
    code: int
    attack: int
    defense: int
    level: int = 4


@dataclass(frozen=True)
class Monster:
    slot: int
    card: Card | None
    face_up: bool
    in_attack: bool


@dataclass(frozen=True)
class Observation:
    own: tuple[Monster, ...]
    opposing: tuple[Monster, ...]
    hand: tuple[Card, ...]
    opposing_hand_count: int
    life: int
    opposing_life: int
    turn: int
    attacking: Monster | None = None


@dataclass(frozen=True)
class Choice:
    index: int
    action: str
    card: Card | None = None
    slot: int | None = None
    direct: bool = False
    slots: tuple[int, ...] = ()
    opposing_target: bool = False

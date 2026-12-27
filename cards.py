from __future__ import annotations

import random
from dataclasses import dataclass

SUITS = ("♠", "♥", "♦", "♣")
RANKS = ("6", "7", "8", "9", "10", "J", "Q", "K", "A")
_RANK_INDEX = {r: i for i, r in enumerate(RANKS)}


@dataclass(frozen=True, slots=True)
class Card:
    rank: str
    suit: str

    def __str__(self) -> str:
        return f"{self.rank}{self.suit}"

    @property
    def value(self) -> int:
        return _RANK_INDEX[self.rank]

    def to_dict(self) -> dict:
        return {"r": self.rank, "s": self.suit}

    @staticmethod
    def from_dict(d: dict) -> "Card":
        return Card(d["r"], d["s"])


def new_deck(rng: random.Random | None = None) -> list[Card]:
    deck = [Card(r, s) for s in SUITS for r in RANKS]
    (rng or random).shuffle(deck)
    return deck


def beats(attack: Card, defend: Card, trump: str) -> bool:
    if defend.suit == attack.suit:
        return defend.value > attack.value
    return defend.suit == trump and attack.suit != trump
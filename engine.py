from __future__ import annotations

import random
from typing import Optional

from cards import Card, beats, new_deck

MAX_TABLE = 6
HAND_SIZE = 6


class IllegalMove(Exception):
    """Ход нарушает правила; str(exc) можно показывать игроку как есть."""


class DurakGame:
    def __init__(self, players, hands, deck, trump, trump_card, table,
                 attacker, defender, phase="attack", taking=False,
                 discard=None, finished=False, loser=None):
        self.players: list[int] = players
        self.hands: dict[int, list[Card]] = hands
        self.deck: list[Card] = deck
        self.trump: str = trump
        self.trump_card: Optional[Card] = trump_card
        self.table: list[list] = table
        self.attacker: int = attacker
        self.defender: int = defender
        self.phase: str = phase          # attack | defend | add | over
        self.taking: bool = taking       # защищающийся забрал, атакующий досыпает
        self.discard: list[Card] = discard or []
        self.finished: bool = finished
        self.loser: Optional[int] = loser

    # ---------- раздача ----------

    @classmethod
    def start(cls, players, rng: random.Random | None = None) -> "DurakGame":
        rng = rng or random.Random()
        deck = new_deck(rng)
        hands = {p: [] for p in players}
        last_dealt = None
        for _ in range(HAND_SIZE):
            for p in players:
                last_dealt = deck.pop(0)
                hands[p].append(last_dealt)
        if deck:
            trump_card = deck[-1]
        else:
            trump_card = last_dealt          # стол на шестерых: колода разошлась целиком
        trump = trump_card.suit
        attacker = cls._lowest_trump(players, hands, trump)
        if attacker is None:
            attacker = rng.choice(players)
        defender = players[(players.index(attacker) + 1) % len(players)]
        return cls(players=list(players), hands=hands, deck=deck, trump=trump,
                   trump_card=trump_card if deck else None, table=[],
                   attacker=attacker, defender=defender)

    @staticmethod
    def _lowest_trump(players, hands, trump) -> Optional[int]:
        best, best_val = None, 999
        for p in players:
            for c in hands[p]:
                if c.suit == trump and c.value < best_val:
                    best, best_val = p, c.value
        return best

    # ---------- утилиты ----------

    def actor(self) -> int:
        return self.attacker if self.phase in ("attack", "add") else self.defender

    def _hand(self, pid: int) -> list[Card]:
        hand = self.hands.get(pid)
        if hand is None:
            raise IllegalMove("вы не участвуете в этой партии")
        return hand

    def _card(self, pid: int, idx: int) -> Card:
        hand = self._hand(pid)
        if not isinstance(idx, int) or not 0 <= idx < len(hand):
            raise IllegalMove("такой карты нет в руке")
        return hand[idx]

    def open_pair(self):
        for pair in self.table:
            if pair[1] is None:
                return pair
        return None

    def _guard_over(self) -> None:
        if self.finished or self.phase == "over":
            raise IllegalMove("партия уже закончена")

    # ---------- действия ----------

    def play_attack(self, pid: int, idx: int) -> None:
        self._guard_over()
        if self.phase != "attack":
            raise IllegalMove("сейчас нельзя ходить в атаку")
        if pid != self.attacker:
            raise IllegalMove("атакует другой игрок")
        card = self._card(pid, idx)
        self._hand(pid).pop(idx)
        self.table.append([card, None])
        self.phase = "defend"

    def play_defend(self, pid: int, idx: int) -> None:
        self._guard_over()
        if self.phase != "defend":
            raise IllegalMove("сейчас не время отбиваться")
        if pid != self.defender:
            raise IllegalMove("отбивается другой игрок")
        pair = self.open_pair()
        if pair is None:
            raise IllegalMove("нечего бить")
        card = self._card(pid, idx)
        if not beats(pair[0], card, self.trump):
            raise IllegalMove(f"{card} не бьёт {pair[0]}")
        self._hand(pid).pop(idx)
        pair[1] = card
        self.taking = False
        self.phase = "add"
        self._auto_finish()

    def take(self, pid: int) -> None:
        self._guard_over()
        if self.phase != "defend":
            raise IllegalMove("сейчас не время забирать")
        if pid != self.defender:
            raise IllegalMove("отбивается другой игрок")
        self.taking = True
        self.phase = "add"
        self._auto_finish()

    def available_throws(self) -> list[int]:
        if self.phase != "add":
            return []
        defender_cards = len(self.hands[self.defender])
        limit = MAX_TABLE if self.taking else min(MAX_TABLE, defender_cards)
        if len(self.table) >= limit or (self.taking and defender_cards == 0):
            return []
        ranks = {c.rank for pair in self.table for c in pair if c is not None}
        hand = self.hands[self.attacker]
        return [i for i, c in enumerate(hand) if c.rank in ranks]

    def play_add(self, pid: int, idx: int) -> None:
        self._guard_over()
        if self.phase != "add":
            raise IllegalMove("сейчас нельзя подкидывать")
        if pid != self.attacker:
            raise IllegalMove("подкидывает только атакующий")
        if idx not in self.available_throws():
            raise IllegalMove("эту карту нельзя подкинуть")
        card = self._hand(pid).pop(idx)
        self.table.append([card, None])
        if self.taking:
            self.phase = "add"
            self._auto_finish()
        else:
            self.phase = "defend"

    def pass_turn(self, pid: int) -> None:
        self._guard_over()
        if self.phase != "add":
            raise IllegalMove("сейчас нечего завершать")
        if pid != self.attacker:
            raise IllegalMove("решает атакующий игрок")
        if not self.taking and self.open_pair() is not None:
            raise IllegalMove("на столе есть небитая карта")
        self._resolve(defender_took=self.taking)

    # ---------- разрешение круга ----------

    def _auto_finish(self) -> None:
        if not self.finished and self.phase == "add" and not self.available_throws():
            self._resolve(defender_took=self.taking)

    def _resolve(self, defender_took: bool) -> None:
        cards = [c for pair in self.table for c in pair if c is not None]
        if defender_took:
            self.hands[self.defender].extend(cards)
        else:
            self.discard.extend(cards)
        self.table.clear()
        self.taking = False
        self._draw()
        self._rotate(defender_took)

    def _draw(self) -> None:
        n = len(self.players)
        start = self.players.index(self.attacker)
        order = [self.players[(start + k) % n] for k in range(n)]
        for pid in order:
            hand = self.hands[pid]
            while self.deck and len(hand) < HAND_SIZE:
                hand.append(self.deck.pop(0))
        if not self.deck:
            self.trump_card = None      # козырь уже на руках, в колоде пусто

    def _rotate(self, defender_took: bool) -> None:
        active = [p for p in self.players if self.hands[p]]
        if len(active) <= 1:
            self.finished = True
            self.phase = "over"
            self.loser = active[0] if active else None
            return
        old_attacker, old_defender = self.attacker, self.defender

        def after(pid: int) -> int:
            n = len(self.players)
            i = self.players.index(
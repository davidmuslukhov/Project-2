"""Drink Roulette rules, glasses, cards, and the three-glass deck."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

import reflux_progress as progress


POTENCY_MIN = -99
POTENCY_MAX = 99
HAND_LIMIT = 9
COIN_CAP = progress.COIN_CAP
STARTING_LIMIT = 15
STARTING_LIVES = 0
CUPS_PER_DEAL = 3
FEMME_LIMITS = (6, 12, 18)
OVERKILL = progress.OVERKILL
CHANGE_COSTS = {1: 10, 2: 20, 3: 30, 4: 40, 5: 50}
RESULT_HOLD = 1.25
CARD_HOLD = 0.75
TRICK_TAX = 15

HOUSE_RULES = {rule_id: (info[0], info[1], info[2]) for rule_id, info in progress.RULES.items()}


def clamp_potency(value: int) -> int:
    """Clamp a cup potency into the legal -99..99 range."""
    return max(POTENCY_MIN, min(POTENCY_MAX, int(value)))


@dataclass
class Cup:
    """A single glass waiting in the roulette queue."""

    name: str
    potency: int
    revealed: bool = False
    tier: int = 1
    mystery: bool = False
    deals_card: bool = True

    def __post_init__(self) -> None:
        self.potency = clamp_potency(self.potency)
        self.tier = max(1, min(3, int(self.tier)))

    def mutate(self, new_potency: int) -> None:
        """Change potency after a card effect and flag the cup as Mystery."""
        clamped = clamp_potency(new_potency)
        if clamped != self.potency:
            self.mystery = True
        self.potency = clamped


@dataclass
class Card:
    """A deception card the player may play before a cup action."""

    name: str
    description: str
    min_overload_required: int
    effect_id: str

    def required_overload(self, player_limit: int) -> int:
        """Return the level-1 overload gate for this card."""
        if self.effect_id == "kiss":
            return max(0, player_limit - 4)
        if self.effect_id in progress.CARD_REQ:
            return progress.CARD_REQ[self.effect_id][0]
        return self.min_overload_required

@dataclass
class Contestant:
    """A roulette participant: the player or Femme Soule."""

    name: str
    overload: int = 0
    limit: int = STARTING_LIMIT
    lives: int = 1
    coins: int = 0
    hand: list[Card] = field(default_factory=list)
    hand_limit: int = 2

    def is_busted(self) -> bool:
        """True when overload has reached the Limit. An exact hit counts."""
        return self.limit <= 0 or self.overload >= self.limit

    def add_card(self, card: Card) -> bool:
        """Add a card if the hand has room. Return False when the hand is full."""
        if len(self.hand) >= self.hand_limit:
            return False
        self.hand.append(card)
        return True

    def reset_round(self) -> None:
        """Clear overload at the start of a round or after a survived bust."""
        self.overload = 0

    def add_coins(self, amount: int) -> int:
        """Credit coins without exceeding the 999 cap. Return the amount kept."""
        before = self.coins
        self.coins = min(COIN_CAP, self.coins + max(0, amount))
        return self.coins - before

    def apply_overload(self, potency: int) -> None:
        """Add cup potency to overload, never dropping below zero."""
        self.overload = max(0, self.overload + potency)

    def near_limit(self) -> bool:
        """True when this contestant is at or above 75% of their Limit."""
        if self.limit <= 0:
            return True
        return self.overload >= int(self.limit * 0.75)


def make_card(effect_id: str) -> Card:
    """Build a fresh Card instance for a known effect id."""
    name, description = progress.CARD_INFO[effect_id]
    need = 0
    if effect_id in progress.CARD_REQ:
        need = progress.CARD_REQ[effect_id][0]
    elif effect_id == "kiss":
        need = 11
    return Card(name, description, need, effect_id)


CARD_WEIGHTS = (("check", 70), ("double_fist", 20), ("cool_off", 10))


def weighted_card(tier: int = 1) -> Card:
    """Draw a basic card. Base liquors favor Check."""
    del tier
    ids = [item[0] for item in CARD_WEIGHTS]
    weights = [item[1] for item in CARD_WEIGHTS]
    return make_card(random.choices(ids, weights=weights, k=1)[0])


def make_drink(spec: tuple[str, int, int, bool], revealed: bool = False) -> Cup:
    """Build one glass from a drink spec."""
    name, potency, tier, deals = spec
    cup = Cup(name, potency, revealed, tier)
    cup.deals_card = deals
    return cup


class Deck:
    """Pours three-glass combinations and draws basic cards."""

    def _roll_drink(self, kind: str, weak: list[str], strong: list[str], boost: Optional[str]) -> str:
        """Roll one glass. House Specials share the roll, and a boosted drink weighs double."""
        pool = list(weak if kind == "weak" else strong)
        weights = []
        for name in pool:
            weight = progress.DRINK_WEIGHTS.get(name, 10)
            if boost and name == boost:
                weight *= 2
            weights.append(weight)
        return random.choices(pool, weights=weights, k=1)[0]

    def _spec_for(self, name: str, potency: Optional[int] = None) -> tuple[str, int, int, bool]:
        """Return a drink spec, optionally overriding strength."""
        base, family = progress.DRINKS[name]
        strength = base if potency is None else potency
        tier = 1 if strength <= 1 else 2 if strength < 9 else 3
        return (name, strength, tier, family is not None)

    def generate_combo(
        self,
        rules: Optional[list[str]] = None,
        drinks: Optional[list[str]] = None,
        boost: Optional[str] = None,
        astaquila: Optional[int] = None,
        multiplier: int = 1,
    ) -> list[Cup]:
        """Pour three glasses. The combination is visible until it is locked in."""
        active = set(rules or [])
        pool = list(drinks or ["Hellmouth", "Hellquila"])
        weak = [name for name in pool if progress.DRINKS[name][0] == 1]
        strong = [name for name in pool if progress.DRINKS[name][0] >= 5]
        if not weak:
            weak = ["Hellmouth"]
        if not strong:
            strong = ["Hellquila"]
        roll = random.random()
        if roll < 0.45:
            strengths = ["strong", "weak", "weak"]
        elif roll < 0.90:
            strengths = ["strong", "strong", "weak"]
        elif roll < 0.95:
            strengths = ["weak", "weak", "weak"]
        else:
            strengths = ["strong", "strong", "strong"]
        if "sudden" in active:
            strengths = ["strong", "strong", "strong"]
        names = [self._roll_drink(kind, weak, strong, boost) for kind in strengths]
        if "armageddon" in active:
            names = [random.choice(("Water", "Hellspirytus")) for _ in range(3)]
        slots = [0, 1, 2]
        random.shuffle(slots)
        slot = 0
        if "armageddon" not in active:
            if "water" in active:
                names[slots[slot]] = "Water"
                slot += 1
            if "spirit" in active:
                names[slots[slot]] = "Hellspirytus"
                slot += 1
        if astaquila is not None and "astaquila" in active:
            names[slots[slot]] = "Astaquila"
        cups = []
        for name in names:
            potency = astaquila if name == "Astaquila" and astaquila is not None else None
            cups.append(make_drink(self._spec_for(name, potency), revealed=True))
        if multiplier > 1:
            for cup in cups:
                if cup.potency > 0:
                    cup.potency = clamp_potency(cup.potency * multiplier)
        return cups

    def combination_text(self, queue: list[Cup]) -> str:
        """Describe the current glasses by name and strength, ignoring order."""
        counts: dict[tuple[str, int], int] = {}
        for cup in queue:
            key = (cup.name, cup.potency)
            counts[key] = counts.get(key, 0) + 1
        parts = [
            f"{count} {name} ({potency})"
            for (name, potency), count in sorted(counts.items(), key=lambda item: item[0][1])
        ]
        return ", ".join(parts) if parts else "none"

    def summarize_hidden(self, queue: list[Cup]) -> str:
        """Show the locked ABV numbers without naming which glass holds which."""
        numbers = ", ".join(str(cup.potency) for cup in sorted(queue, key=lambda cup: cup.potency))
        hidden = [cup for cup in queue if not cup.revealed]
        if not hidden:
            return f"ABV {numbers}. Every glass is face up."
        if len(hidden) == 1:
            return f"ABV {numbers}. One glass is still dark."
        return f"ABV {numbers}. {len(hidden)} glasses are still dark."

    def card_for_drink(self, drink_name: str, queued: Optional[str]) -> tuple[Optional[Card], Optional[str]]:
        """Deal the card for a drunk glass. A House Special arrives on the next draw."""
        family = progress.DRINKS.get(drink_name, (0, None))[1]
        if family is None:
            return None, queued
        if queued:
            return make_card(queued), family if family != "basic" else None
        if family == "basic":
            return weighted_card(), None
        return weighted_card(), family

"""Story progress, player LEVEL, drinks, cards, souls, and save data."""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass, field
from typing import Optional


SAVE_NAME = "drink_roulette_save.json"
RUN_SAVE_NAME = "drink_roulette_run.json"
COIN_CAP = 999
STARTING_COINS = 100
SOUL_PRICE = 50
CURSED_PRICE = 10
OVERKILL = 10



# XP needed to leave the current player LEVEL. Index 0 is unused.
LEVEL_XP = (
    0,
    30, 33, 37, 41, 45, 50, 54, 59, 64,
    69, 75, 80, 86, 92, 98, 105, 111, 118, 125,
)
# Strong, and every 99 Showdowns run, use the larger XP table. Total to LEVEL 20 is 1934.
LEVEL_XP_STRONG = (
    0,
    33, 38, 44, 50, 57, 64, 71, 79, 87,
    96, 105, 114, 124, 134, 145, 156, 167, 179, 191,
)
LEVEL_MAX = {level: 14 + level for level in range(1, 21)}
LEVEL_HAND = {
    1: 2, 2: 3, 3: 3, 4: 3, 5: 3,
    6: 4, 7: 4, 8: 4, 9: 4, 10: 4,
    11: 5, 12: 5, 13: 5, 14: 5, 15: 5,
    16: 6, 17: 6, 18: 6, 19: 6, 20: 7,
}
LEVEL_START_CARDS = {level: (2 if level >= 15 else 1 if level >= 6 else 0) for level in range(1, 21)}
LEVEL_SOULS = {
    1: 3, 2: 3, 3: 3, 4: 3, 5: 4,
    6: 4, 7: 4, 8: 4, 9: 4, 10: 5,
    11: 5, 12: 5, 13: 5, 14: 5, 15: 6,
    16: 6, 17: 6, 18: 6, 19: 6, 20: 7,
}

STORY_LIMITS = {
    1: (6, 12, 18),
    2: (36, 42, 48),
    3: (66, 72, 78),
    4: (108, 138, 168),
}

# name, ABV, card family. card family None means the drink deals no card.
DRINKS = {
    "Hellmouth": (1, "basic"),
    "Hellquila": (5, "basic"),
    "Water": (-3, None),
    "Hellspirytus": (9, None),
    "Lucifabsinthe": (1, "heaven"),
    "Belphemead": (1, "bell"),
    "Asmoretto": (1, "kiss"),
    "Satavodka": (5, "breakthrough"),
    "Mammotreau": (5, "blessing"),
    "Leviavit": (5, "reset"),
    "Beelzebourbon": (5, "doping"),
    "Astaquila": (0, None),
}

SIN_FAMILIES = {
    "pride": ("Prideful", "Lucifabsinthe", "heaven"),
    "sloth": ("Slothful", "Belphemead", "bell"),
    "lust": ("Lustful", "Asmoretto", "kiss"),
    "wrath": ("Wrathful", "Satavodka", "breakthrough"),
    "greed": ("Greedy", "Mammotreau", "blessing"),
    "envy": ("Envious", "Leviavit", "reset"),
    "gluttony": ("Gluttonous", "Beelzebourbon", "doping"),
}

CARD_INFO = {
    "check": ("Check", "Turn one dark glass face up."),
    "double_fist": ("Double-Fist", "Drink two glasses. Femme takes the last. Higher ranks can halve both hits."),
    "cool_off": ("Cool Off", "Lower intoxication, and lower your Limit with it."),
    "heaven": ("Heaven or Hell", "Turn one glass into Water or Hellspirytus."),
    "bell": ("Bell of Confusion", "Femme drinks two of the three glasses."),
    "kiss": ("Pukey Kiss", "This turn's intoxication goes to Femme. After the draw, the hand empties."),
    "breakthrough": ("Breakthrough", "Smash a glass. Femme drinks one of the others."),
    "blessing": ("Demon's Blessing", "Multiply the strength of one glass."),
    "reset": ("Resetting Shot", "Throw the hand away and draw a new one."),
    "doping": ("Doping", "Each glass you drink deals a Demon's Liver."),
    "liver": ("Demon's Liver", "Each glass hits softer while this lasts."),
    "bad_buzz": ("Bad Buzz", "Each glass hits harder while this lasts."),
}

CARD_REQ = {
    "check": (1, 13, 25, 37),
    "double_fist": (2, 14, 26, 38),
    "cool_off": (2, 14, 26, 38),
    "heaven": (2, 14, 26, 38),
    "bell": (10, 22, 34, 46),
    "breakthrough": (2, 14, 26, 38),
    "blessing": (10, 22, 34, 46),
    "reset": (2, 14, 26, 38),
    "doping": (1, 13, 25, 37),
}
KISS_REQ = (4, 3, 2, 1)
FINISHING_CARDS = {"double_fist", "bell", "breakthrough", "kiss"}
PASSIVE_CARDS = {"liver", "bad_buzz"}

RULES = {
    "water": ("Water Chaser", 50, "One glass is Water. Water lowers intoxication by 3.", (1, 2)),
    "double": ("Double", 100, "Drink strength and coins are doubled. The next rule comes sooner.", (1, 2, 5)),
    "spirit": ("Hellspirytus", 100, "One glass is Hellspirytus, strength 9.", (1,)),
    "triple": ("Triple", 100, "Drink strength and coins are tripled. The next rule comes next turn.", (3, 4, 5)),
    "chaos": ("Chaos Trick", 100, "Cards in your hand become random cards.", (1, 2, 3, 4, 5)),
    "sudden": ("Sudden Death", 100, "Only drinks of strength 5 or more are poured.", (2, 3, 4, 5)),
    "astaquila": ("Astaquila", 200, "Femme's intoxication is halved. One glass is Astaquila.", (3, 4)),
    "fog": ("Brain Fog", 200, "Cards need 20 more intoxication. Pukey Kiss is exempt.", (2, 3, 4, 5)),
    "armageddon": ("Armageddon", 200, "Glasses are only Water or Hellspirytus.", (3, 4, 5)),
    "limit": ("Limit", 200, "Only one card type can be played.", (3, 4, 5)),
    "decree": ("Demon's Decree", 200, "Femme recovers the strength of what she drinks.", (3, 4, 5)),
    "hangover": ("Hangover", 200, "One card in your hand becomes Bad Buzz.", (4, 5)),
    "tax": ("Trick Tax", 200, "Playing a card costs coins.", (2, 3, 4, 5)),
    "last_call": ("Last Call", 300, "Only an Overkill beats Femme.", (3, 4, 5)),
    "blessing_rule": ("Femme's Blessing", 300, "Your Limit falls by 10 unless your intoxication rises more than Femme's.", (4, 5)),
}

VIRTUE_SOULS = (
    ("benevolent", "Benevolent Soul", 1),
    ("hopeful", "Hopeful Soul", 2),
    ("faithful", "Faithful Soul", 3),
    ("just", "Just Soul", 4),
    ("prudent", "Prudent Soul", 4),
    ("courageous", "Courageous Soul", 5),
    ("disciplined", "Disciplined Soul", 5),
)

ONE_ROUND = (
    ("blessed", "Blessed Soul", "Next showdown: one extra card, and cards wake 3 sooner."),
    ("drunkard", "Drunkard's Soul", "Next showdown: Limit +6."),
    ("miser", "Miser's Soul", "Next showdown: coins gained are doubled."),
    ("intolerant", "Intolerant Soul", "Next showdown: one extra free Change each turn."),
)

CURSED = (
    (1, "Limit +5, and one free Change each turn."),
    (2, "Limit +8, and one free Change each turn."),
    (3, "Limit +12, and one free Change each turn."),
)

ENDINGS = {
    "perdition": ("PERDITION", "No candle remains.\nFemme keeps the stool warm."),
    "darling": ("DARLING DIED", "The restroom stairs give way.\nThe bar goes quiet."),
    "self": ("SELF-POLLUTION", "Your Limit is gone.\nThe next glass ends the night alone."),
    "riveder": ("RIVEDER LE STELLE", "The door opens on a quieter Hell.\nYou walk out under the stars."),
    "cocyrus": ("COCYTUS", "Three cursed souls answer the door.\nThe cold closes in."),
    "pandora": ("PANDORA'S BOX", "The third painting opens.\nThe bar forgets your name."),
    "lussuria": ("LUSSURIA", "The third visit ends the story.\nFemme does not send you back."),
    "behold": ("BEHOLD, HELL IS WITHIN YOU", "You close Hell without the fragment.\nThe fire stays in the room."),
    "goddess": ("GODDESS REGAINED", "You close Hell and the glasses stop.\nThe bar lets you go."),
    "paradise": ("PARADISE LOST", "You keep toasting.\nThe night does not end, and 99 Showdowns open."),
    "toast": ("A TOAST TO HELL", "Ninety-nine showdowns.\nThe last glass is a toast."),
}


def candles_for_level(level: int) -> int:
    """Return candles granted by player LEVEL. LEVEL 1 and 2 have none."""
    if level >= 10:
        return 3
    if level >= 6:
        return 2
    if level >= 3:
        return 1
    return 0


def xp_table(strong: bool, hell: bool = False) -> tuple[int, ...]:
    """Return the XP needed to leave each player LEVEL."""
    return LEVEL_XP_STRONG if strong or hell else LEVEL_XP


def hell_limit(hell_round: int) -> int:
    """Return Femme's Straight Limit for one 99 Showdowns round."""
    round_number = max(1, min(99, int(hell_round)))
    limit = 5 + round_number
    for jump in range(1, round_number // 9 + 1):
        limit += 8 + jump
    return limit


def femme_limit(story_level: int, round_number: int, hell_round: int = 0, strong: bool = False) -> int:
    """Return Femme's Limit for the current story round."""
    if story_level >= 5:
        limit = hell_limit(hell_round)
    else:
        limits = STORY_LIMITS.get(story_level, STORY_LIMITS[1])
        index = max(1, min(3, round_number)) - 1
        limit = limits[index]
    if strong:
        return int(round(limit * 1.5))
    return limit


def card_level_for(effect_id: str, basic_level: int, sin_levels: dict[str, int]) -> int:
    """Return the unlocked level of a card family."""
    if effect_id in {"check", "double_fist", "cool_off"}:
        return max(1, min(4, basic_level))
    for family, (_title, _drink, card_id) in SIN_FAMILIES.items():
        if card_id == effect_id:
            return max(1, min(4, sin_levels.get(family, 1)))
    return 1


def play_level(effect_id: str, unlocked: int, overload: int, limit: int, fog: bool) -> int:
    """Return the highest card level the current intoxication can play."""
    if effect_id in PASSIVE_CARDS:
        return 0
    best = 0
    for level in range(1, unlocked + 1):
        if effect_id == "kiss":
            need = max(0, limit - KISS_REQ[level - 1])
        else:
            need = CARD_REQ[effect_id][level - 1]
            if fog:
                need += 20
        if overload >= need:
            best = level
    return best


def requirement_text(effect_id: str, unlocked: int, overload: int, limit: int, fog: bool) -> str:
    """Return the lock text for a card that cannot be played yet."""
    level = play_level(effect_id, unlocked, overload, limit, fog)
    if level:
        return ""
    if effect_id == "kiss":
        need = max(0, limit - KISS_REQ[0])
    elif effect_id in CARD_REQ:
        need = CARD_REQ[effect_id][0] + (20 if fog and effect_id != "kiss" else 0)
    else:
        return "passive"
    return f"{need}+"


@dataclass
class MetaSave:
    """Progress that survives a loss and a new game."""

    coins: int = STARTING_COINS
    player_level: int = 1
    xp: int = 0
    endings: list[str] = field(default_factory=list)
    lust_unlocked: bool = False
    nights: int = 0
    paintings: int = 0
    hell_mode: bool = False
    notes: list[str] = field(default_factory=list)
    achievements: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "coins": self.coins,
            "player_level": self.player_level,
            "xp": self.xp,
            "endings": list(self.endings),
            "lust_unlocked": self.lust_unlocked,
            "nights": self.nights,
            "paintings": self.paintings,
            "hell_mode": self.hell_mode,
            "notes": list(self.notes),
            "achievements": list(self.achievements),
        }


def save_path() -> str:
    """Return the save file beside this module."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), SAVE_NAME)


def run_save_path() -> str:
    """Return the unfinished-night save beside this module."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), RUN_SAVE_NAME)


RUN_PHASES = {"lineup", "player", "explore", "result", "rule", "discard", "bust", "draw", "round_win"}


def write_run(data: dict) -> None:
    """Write an unfinished night through a temp file so a crash cannot leave half a save."""
    path = run_save_path()
    temp_path = path + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp_path, path)


def load_run() -> Optional[dict]:
    """Load an unfinished night, or return None when none is waiting."""
    path = run_save_path()
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or data.get("phase") not in RUN_PHASES:
        return None
    return data


def clear_run() -> None:
    """Delete the unfinished-night save."""
    path = run_save_path()
    if os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass


def run_to_dict(run: RunState) -> dict:
    """Serialize story progress for an unfinished night."""
    return {
        "story_level": run.story_level,
        "round_number": run.round_number,
        "hell_round": run.hell_round,
        "keys": run.keys,
        "fragment": run.fragment,
        "swallowed": sorted(run.swallowed),
        "sin_tier": dict(run.sin_tier),
        "basic_level": run.basic_level,
        "virtue": run.virtue,
        "cursed": run.cursed,
        "limit_loss": run.limit_loss,
        "hand_bonus": run.hand_bonus,
        "next_round": run.next_round,
        "boost_drink": run.boost_drink,
        "paintings_run": run.paintings_run,
        "overkill_loss": run.overkill_loss,
        "room_ready": run.room_ready,
        "pending_key": run.pending_key,
        "chat_boost": run.chat_boost,
        "strong": run.strong,
        "room_visited": run.room_visited,
        "story_coins": run.story_coins,
        "story_player_level": run.story_player_level,
        "story_xp": run.story_xp,
    }


def run_from_dict(data: dict) -> RunState:
    """Restore story progress from an unfinished night."""
    run = RunState()
    run.story_level = max(1, int(data.get("story_level", 1)))
    run.round_number = max(1, int(data.get("round_number", 1)))
    run.hell_round = max(0, int(data.get("hell_round", 0)))
    run.keys = int(data.get("keys", 0))
    run.fragment = bool(data.get("fragment", False))
    run.swallowed = {str(item) for item in data.get("swallowed", [])}
    run.sin_tier = {str(key): int(value) for key, value in dict(data.get("sin_tier", {})).items()}
    run.basic_level = max(1, min(4, int(data.get("basic_level", 1))))
    run.virtue = max(0, int(data.get("virtue", 0)))
    run.cursed = max(0, min(3, int(data.get("cursed", 0))))
    run.limit_loss = max(0, int(data.get("limit_loss", 0)))
    run.hand_bonus = max(0, int(data.get("hand_bonus", 0)))
    next_round = data.get("next_round")
    run.next_round = str(next_round) if next_round else None
    boost = data.get("boost_drink")
    run.boost_drink = str(boost) if boost else None
    run.paintings_run = max(0, int(data.get("paintings_run", 0)))
    run.overkill_loss = bool(data.get("overkill_loss", False))
    run.room_ready = bool(data.get("room_ready", False))
    pending = data.get("pending_key")
    run.pending_key = str(pending) if pending else None
    run.chat_boost = bool(data.get("chat_boost", False))
    run.strong = bool(data.get("strong", False))
    run.room_visited = bool(data.get("room_visited", False))
    run.story_coins = int(data.get("story_coins", -1))
    run.story_player_level = max(1, min(20, int(data.get("story_player_level", 1))))
    run.story_xp = max(0, int(data.get("story_xp", 0)))
    return run


def load_meta() -> MetaSave:
    """Load persistent progress, or start a fresh save."""
    path = save_path()
    if not os.path.isfile(path):
        return MetaSave()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return MetaSave()
    meta = MetaSave()
    meta.coins = max(0, min(COIN_CAP, int(data.get("coins", STARTING_COINS))))
    meta.player_level = max(1, min(20, int(data.get("player_level", 1))))
    meta.xp = max(0, int(data.get("xp", 0)))
    meta.endings = [str(item) for item in data.get("endings", [])]
    meta.lust_unlocked = bool(data.get("lust_unlocked", False))
    meta.nights = max(0, int(data.get("nights", 0)))
    meta.paintings = max(0, min(3, int(data.get("paintings", 0))))
    meta.hell_mode = bool(data.get("hell_mode", False)) or "paradise" in meta.endings
    meta.notes = [str(item) for item in data.get("notes", [])]
    meta.achievements = [str(item) for item in data.get("achievements", []) if str(item) in ACHIEVEMENTS]
    for ending_id in meta.endings:
        unlock = ENDING_ACHIEVEMENTS.get(ending_id)
        if unlock and unlock not in meta.achievements:
            meta.achievements.append(unlock)
    return meta


def write_meta(meta: MetaSave) -> None:
    """Write persistent progress."""
    meta.coins = max(0, min(COIN_CAP, meta.coins))
    with open(save_path(), "w", encoding="utf-8") as handle:
        json.dump(meta.to_dict(), handle, indent=2)


def add_xp(meta: MetaSave, amount: int, strong: bool = False, hell: bool = False) -> list[int]:
    """Add drinking XP and return every player LEVEL newly reached."""
    gained: list[int] = []
    table = xp_table(strong, hell)
    if amount <= 0 or meta.player_level >= 20:
        return gained
    meta.xp += amount
    while meta.player_level < 20 and meta.xp >= table[meta.player_level]:
        meta.xp -= table[meta.player_level]
        meta.player_level += 1
        gained.append(meta.player_level)
    if meta.player_level >= 20:
        meta.xp = 0
    return gained


@dataclass
class SoulOffer:
    """One soul waiting on the bar."""

    soul_id: str
    name: str
    detail: str
    price: int
    spot: str


@dataclass
class RunState:
    """Story progress for the current run."""

    story_level: int = 1
    round_number: int = 1
    hell_round: int = 0
    keys: int = 0
    fragment: bool = False
    swallowed: set[str] = field(default_factory=set)
    sin_tier: dict[str, int] = field(default_factory=dict)
    basic_level: int = 1
    virtue: int = 0
    cursed: int = 0
    limit_loss: int = 0
    hand_bonus: int = 0
    next_round: Optional[str] = None
    boost_drink: Optional[str] = None
    paintings_run: int = 0
    overkill_loss: bool = False
    room_ready: bool = False
    pending_key: Optional[str] = None
    chat_boost: bool = False
    strong: bool = False
    room_visited: bool = False
    story_coins: int = -1
    story_player_level: int = 1
    story_xp: int = 0

    def unlocked_drinks(self, lust_unlocked: bool) -> list[str]:
        """Return drinks that can appear in a combination."""
        del lust_unlocked
        names = ["Hellmouth", "Hellquila"]
        for family, (_title, drink, _card) in SIN_FAMILIES.items():
            if self.sin_tier.get(family, 0) >= 1:
                names.append(drink)
        return names


def sin_soul_id(family: str, tier: int) -> str:
    return f"{family}_{tier}"


def available_souls(run: RunState, meta: MetaSave, restroom: bool) -> list[SoulOffer]:
    """Build the souls that can appear in this exploration."""
    offers: list[SoulOffer] = []
    if restroom:
        nxt = run.cursed + 1
        if nxt <= 3:
            offers.append(SoulOffer(f"cursed_{nxt}", f"Cursed Soul {nxt}", CURSED[nxt - 1][1], CURSED_PRICE, "mirror"))
        return offers

    if run.pending_key == "silver":
        offers.append(SoulOffer("silver", "Silver Soul", "The Silver Key. Your hand grows by one.", 0, "mirror"))
    elif run.pending_key == "golden":
        offers.append(SoulOffer("golden", "Golden Soul", "The Golden Key. Your hand grows by one.", 0, "mirror"))

    for family, (title, drink, _card) in SIN_FAMILIES.items():
        tier = run.sin_tier.get(family, 0) + 1
        if tier > 5:
            continue
        if family == "lust" and not meta.lust_unlocked:
            continue
        if family == "envy" and sum(1 for other in SIN_FAMILIES if run.sin_tier.get(other, 0) >= 1) < 4:
            continue
        if tier == 1:
            detail = f"{drink} joins the combination."
        elif tier < 5:
            detail = f"The card from {drink} grows stronger."
        else:
            detail = f"{drink} is poured more often next showdown."
        offers.append(SoulOffer(sin_soul_id(family, tier), f"{title} Soul {tier}", detail, SOUL_PRICE, "shelf"))

    if run.basic_level < 4:
        tier = run.basic_level
        offers.append(SoulOffer(f"lost_{tier}", f"Lost Soul {tier}", "Check, Double-Fist, and Cool Off grow sharper.", SOUL_PRICE, "note"))

    story = 5 if run.story_level >= 5 else run.story_level
    for soul_id, name, gate in VIRTUE_SOULS:
        if soul_id not in run.swallowed and story >= gate:
            offers.append(SoulOffer(soul_id, name, "Your Limit rises by 5 for this night.", SOUL_PRICE, "bottle"))

    for soul_id, name, detail in ONE_ROUND:
        offers.append(SoulOffer(soul_id, name, detail, SOUL_PRICE, "stool"))
    return offers


def choose_souls(run: RunState, meta: MetaSave, restroom: bool) -> list[SoulOffer]:
    """Offer every soul that is currently eligible, each on its home spot."""
    pool = available_souls(run, meta, restroom)
    if restroom:
        return pool
    sin_first = [offer for offer in pool if offer.soul_id.endswith("_1")]
    rest = [offer for offer in pool if not offer.soul_id.endswith("_1")]
    sin_first.sort(key=lambda offer: -DRINK_WEIGHTS.get(SIN_FAMILIES.get(offer.soul_id[:-2], ("", "", ""))[1], 0))
    chosen = rest + sin_first
    for offer in chosen:
        offer.spot = _soul_spot(offer.soul_id, run)
    return chosen


def unlock_achievement(meta: MetaSave, achievement_id: str) -> Optional[str]:
    """Record an achievement once and return its title when it is new."""
    if achievement_id not in ACHIEVEMENTS or achievement_id in meta.achievements:
        return None
    meta.achievements.append(achievement_id)
    return ACHIEVEMENTS[achievement_id][0]


def showdown_payout(player_overload: int, femme_overload: int, femme_limit: int, overkill: bool) -> int:
    """Return the original win coins. A draw uses the same total without Overkill."""
    total = 2 * (max(0, int(player_overload)) + max(0, int(femme_overload)))
    if overkill:
        total += 5 * max(0, int(femme_overload) - int(femme_limit))
    return total


def remember_note(meta: MetaSave, note_id: str) -> None:
    """Add a notes-book entry once."""
    if note_id in NOTES and note_id not in meta.notes:
        meta.notes.append(note_id)


def _soul_spot(soul_id: str, run: RunState) -> str:
    """Return the bar spot where this soul waits."""
    if soul_id in {"silver", "golden"}:
        return "mirror"
    if soul_id.startswith("lost_") or soul_id == "greed_1":
        return "gramophone"
    if soul_id == "lust_1" and run.room_visited:
        return "left_painting"
    if soul_id == "wrath_1":
        return "left_painting"
    if soul_id in {"greed_2", "benevolent", "intolerant"}:
        return "armor"
    if soul_id.split("_")[0] in SIN_FAMILIES:
        return "shelf"
    if soul_id in {item[0] for item in VIRTUE_SOULS}:
        return "bottle"
    if soul_id in {item[0] for item in ONE_ROUND}:
        return "counter"
    return "armor"


def swallow_soul(run: RunState, meta: MetaSave, soul_id: str) -> str:
    """Apply a swallowed soul and return a short result line."""
    if soul_id == "silver":
        run.keys |= 1
        run.hand_bonus += 1
        run.pending_key = None
        run.swallowed.add(soul_id)
        return "The Silver Key is yours. Your hand grows by one."
    if soul_id == "golden":
        run.keys |= 2
        run.hand_bonus += 1
        run.pending_key = None
        run.swallowed.add(soul_id)
        return "The Golden Key is yours. Your hand grows by one."
    if soul_id.startswith("cursed_"):
        run.cursed = max(run.cursed, int(soul_id.split("_")[1]))
        run.swallowed.add(soul_id)
        return "The cursed soul settles in. Your Limit rises."
    if soul_id.startswith("lost_"):
        run.basic_level = min(4, run.basic_level + 1)
        run.swallowed.add(soul_id)
        return "Check, Double-Fist, and Cool Off grow sharper."
    if soul_id in {item[0] for item in VIRTUE_SOULS}:
        run.virtue += 1
        run.swallowed.add(soul_id)
        return "Your Limit rises by 5."
    if soul_id in {item[0] for item in ONE_ROUND}:
        run.next_round = soul_id
        return "The soul will answer at the next showdown."
    if "_" in soul_id:
        family, tier_text = soul_id.rsplit("_", 1)
        if family in SIN_FAMILIES and tier_text.isdigit():
            tier = int(tier_text)
            run.sin_tier[family] = max(run.sin_tier.get(family, 0), tier)
            run.swallowed.add(soul_id)
            drink = SIN_FAMILIES[family][1]
            if tier == 5:
                run.boost_drink = drink
                return f"{drink} will show up more next round."
            return f"{drink} joins the bar."
    return "The soul fades."


def run_limit(meta: MetaSave, run: RunState, extra: int = 0) -> int:
    """Return the player's current Limit."""
    cursed_bonus = (5 if run.cursed >= 1 else 0) + (8 if run.cursed >= 2 else 0) + (12 if run.cursed >= 3 else 0)
    return max(0, LEVEL_MAX[meta.player_level] + run.virtue * 5 + cursed_bonus + extra - run.limit_loss)


def hand_size(meta: MetaSave, run: RunState) -> int:
    """Return the current hand limit."""
    return min(9, LEVEL_HAND[meta.player_level] + run.hand_bonus)


HOUSE_SPECIALS = {drink for _title, drink, _card in SIN_FAMILIES.values()} | {"Astaquila"}
DISCARD_COINS = 20

DRINK_WEIGHTS = {
    "Hellmouth": 20,
    "Hellquila": 20,
    "Satavodka": 20,
    "Lucifabsinthe": 15,
    "Mammotreau": 15,
    "Belphemead": 10,
    "Beelzebourbon": 10,
    "Asmoretto": 5,
    "Leviavit": 5,
}

DRINK_ACHIEVEMENTS = {
    "Water": "water",
    "Hellspirytus": "hellspirytus",
    "Astaquila": "astaquila",
    "Lucifabsinthe": "lucifabsinthe",
    "Belphemead": "belphemead",
    "Asmoretto": "asmoretto",
    "Satavodka": "satavodka",
    "Mammotreau": "mammotreau",
    "Leviavit": "leviavit",
    "Beelzebourbon": "beelzebourbon",
}

ENDING_ACHIEVEMENTS = {
    "perdition": "perdition",
    "lussuria": "lussuria",
    "riveder": "riveder",
    "cocyrus": "im_in",
    "darling": "darling",
    "self": "self",
    "pandora": "pandora",
    "behold": "behold",
    "goddess": "goddess",
    "paradise": "paradise",
}

ACHIEVEMENTS = {
    "first_toast": ("First Toast", "Share the opening toast with Femme Soule."),
    "pukey": ("Pukey", "Win a showdown."),
    "deception": ("Drunken Deception", "Play a Drunken Deception card."),
    "water": ("Water", "Drink Water."),
    "perdition": ("PERDITION", "Lose a showdown with no candles left."),
    "lussuria": ("LUSSURIA", "Visit Femme's room a third time."),
    "riveder": ("RIVEDER LE STELLE", "Open the door with fewer than three Cursed Souls."),
    "im_in": ("I'm In", "Open the door while holding all three Cursed Souls."),
    "darling": ("DARLING DIED", "Fall on the restroom stairs after an Overkill loss."),
    "self": ("SELF-POLLUTION", "Drop your Limit to 0 before choosing a glass."),
    "pandora": ("PANDORA'S BOX", "Open the three paintings in order."),
    "behold": ("BEHOLD, HELL IS WITHIN YOU", "Close Hell without swallowing the memory."),
    "goddess": ("GODDESS REGAINED", "Close Hell after Level 4."),
    "paradise": ("PARADISE LOST", "Keep toasting after Level 4."),
    "lucifabsinthe": ("Lucifabsinthe", "Drink Lucifabsinthe."),
    "mammotreau": ("Mammotreau", "Drink Mammotreau."),
    "asmoretto": ("Asmoretto", "Drink Asmoretto."),
    "leviavit": ("Leviavit", "Drink Leviavit."),
    "beelzebourbon": ("Beelzebourbon", "Drink Beelzebourbon."),
    "satavodka": ("Satavodka", "Drink Satavodka."),
    "belphemead": ("Belphemead", "Drink Belphemead."),
    "hellspirytus": ("Hellspirytus", "Drink Hellspirytus."),
    "astaquila": ("Astaquila", "Drink Astaquila."),
    "engagement": ("Engagement Shot", "Start 99 Showdowns in Hell."),
    "bad_buzz": ("Bad Buzz", "Receive Bad Buzz from Hangover."),
    "kiss": ("Pukey Kiss", "Play Pukey Kiss."),
    "one_night": ("One-Night Stand", "Enter Femme's room after an Overkill win."),
    "ninety_nine": ("99", "Raise a glass to 99."),
    "silver": ("Silver Key", "Swallow the Silver Soul."),
    "golden": ("Golden Key", "Swallow the Golden Soul."),
    "fragment": ("Goddess Fragment", "Win a showdown after playing Pukey Kiss."),
    "bunny": ("Bunny", "Find the black bunny."),
    "cocyrus": ("COCYTUS", "Lose with a candle left and wake in the restroom."),
    "delirium": ("DELIRIUM", "Swallow the pain of reality."),
    "flat_broke": ("Flat Broke", "Spend down to 0 coins."),
}
SKIP_FIVE_COST = 400
SKIP_TEN_COST = 800

NOTES = {
    "bunny": (
        "Bunny",
        "A black shape waited where the liquor runs warm. It left coins, and a scrap: the back room opens after a heavy Overkill, and a lustful toast can shake the third key loose.",
    ),
    "secret": (
        "The back room",
        "Femme keeps a room behind the counter. Drink her far past her Limit, and the door may open.",
    ),
    "fragment": (
        "The third key",
        "Something of the old goddess still sleeps in Femme. Only a lustful toast, played and won, shakes it loose.",
    ),
    "stairs": (
        "The stairs",
        "The restroom stairs are steep. After an Overkill loss, a missed step can end the night.",
    ),
    "keys": (
        "Two keys",
        "The front door wants silver and gold. A third key is the one that closes Hell.",
    ),
    "panel1": (
        "The first painting",
        "The first panel hangs in Femme's room. The next waits in a colder room. Something of the old goddess still sleeps in her, and only a lustful toast shakes it loose.",
    ),
    "panel2": (
        "The second painting",
        "The second panel hangs in the restroom. The last waits beside the armor. The stairs back up are steep after an Overkill loss.",
    ),
    "panel3": (
        "The third painting",
        "The last panel hangs beside the armor. The front door wants silver and gold. A third key is the one that closes Hell.",
    ),
}


def challenge_bonus(cups: list, coin_scale: int = 1) -> tuple[int, float, int, int]:
    """Return Base Score, Type Bonus, House Special, and the Lock In payout."""
    names = [cup.name for cup in cups]
    base = sum(int(cup.potency) for cup in cups)
    if any(name == "Water" for name in names):
        type_bonus = 0.0
    elif len(set(names)) == 1:
        type_bonus = 2.0
    else:
        type_bonus = 1.5
    special = 5 * sum(1 for name in names if name in HOUSE_SPECIALS)
    total = int((base + special) * type_bonus) * max(1, int(coin_scale))
    if total < 0:
        total = 0
    return base, type_bonus, special, total


def rules_for_level(
    story_level: int,
    house_specials: int,
    femme_ratio: float,
    fragment: bool,
    strong: bool = False,
) -> list[str]:
    """Return house rules Femme may propose."""
    level = 5 if story_level >= 5 else story_level
    eased = strong or story_level >= 5
    choices = []
    for rule_id, (_name, _cost, _detail, levels) in RULES.items():
        hell_astaquila = rule_id == "astaquila" and story_level >= 5
        if level not in levels and not (story_level >= 5 and 5 in levels) and not hell_astaquila:
            continue
        if rule_id == "chaos" and house_specials < 2:
            continue
        if rule_id == "astaquila" and (
            (not eased and femme_ratio < 0.5) or (story_level == 3 and not fragment)
        ):
            continue
        if rule_id == "spirit" and story_level != 1:
            continue
        choices.append(rule_id)
        if rule_id == "astaquila" and eased:
            choices.append(rule_id)
    return choices or ["water"]

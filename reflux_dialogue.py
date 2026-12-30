"""Femme Soule's spoken lines. No Panda3D imports."""

from __future__ import annotations

import random
from typing import Optional


def _choice(lines: tuple[str, ...]) -> str:
    """Pick one spoken line."""
    return random.choice(lines)


def stool_prompt(story_level: int, hell_round: int) -> str:
    """Return Femme's invitation when the player sits down."""
    if story_level >= 5:
        return (
            f"Femme keeps the Hell count at {hell_round}.\n"
            "\"Sit. Challenge me, or buy one drink and talk.\""
        )
    if story_level >= 4:
        return "Femme waits behind the bar.\n\"You swallowed the memory. Sit, if you still want the glasses.\""
    if story_level == 3:
        return "Femme waits behind the bar.\n\"Both keys are back. Sit. The door can wait one more pour.\""
    if story_level == 2:
        return "Femme waits behind the bar.\n\"You came back. Challenge me, talk, or keep walking.\""
    return "Femme waits behind the bar.\n\"Sit down. Challenge me, talk, or keep walking.\""


def chat_script(
    story_level: int,
    round_number: int,
    hell_round: int,
    player_ratio: float,
    femme_ratio: float,
    keys: int,
    fragment: bool,
    room_ready: bool,
    nights: int,
) -> str:
    """Return the chat Femme gives for one drink."""
    lines: list[str] = []
    if story_level >= 5:
        lines.append(_choice((
            f"\"Hell {max(1, hell_round)}. I stopped saving you a softer glass.\"",
            "\"Ninety-nine is a long toast. You are still sitting.\"",
            "\"The bar forgets the hour. I do not.\"",
        )))
    elif story_level >= 4:
        lines.append(_choice((
            "\"You swallowed it. I felt the room change.\"",
            "\"The memory is in you now. I only pour what follows.\"",
            "\"Do not ask me to be gentle. You chose the heavier night.\"",
        )))
    elif story_level == 3:
        lines.append(_choice((
            "\"Silver and gold. The door already knows your hands.\"",
            "\"Three showdowns, then a choice. I will not make it for you.\"",
            "\"Close Hell, or open the door. Either way, drink first.\"",
        )))
    elif story_level == 2:
        lines.append(_choice((
            "\"The silver key opened one quiet door. Gold is less polite.\"",
            "\"You kept the first key. I noticed.\"",
            "\"Level two. The glasses hit harder, and so do I.\"",
        )))
    else:
        lines.append(_choice((
            "\"Three glasses. You only owe me the one you choose.\"",
            "\"The first pour is honest. After that, I start to play.\"",
            "\"Sit. Win, and the bar opens. Lose, and the restroom keeps you.\"",
        )))

    if room_ready:
        lines.append("\"The back room is open. I left the door that way.\"")
    elif fragment:
        lines.append("\"Something old moved in me when the glass turned. You did that.\"")
    elif nights > 0:
        lines.append("\"You came back to that room. I remember the visit.\"")
    elif keys & 2:
        lines.append("\"Gold is already yours. Do not spend it cheaply.\"")
    elif keys & 1:
        lines.append("\"Silver suits you. Do not lose it in the mirror.\"")
    elif player_ratio >= 0.75:
        lines.append("\"You are warm already. Finish the drink before you sway.\"")
    elif femme_ratio >= 0.75:
        lines.append("\"I am closer to the floor than I look. Do not get kind.\"")
    elif round_number >= 3:
        lines.append("\"This is the last pour of the level. Make it worth the stool.\"")
    else:
        lines.append(_choice((
            "\"Talk, then. The bottle is already open.\"",
            "\"One drink buys the truth. I decide how much of it.\"",
            "\"Ask. I may answer. I may pour instead.\"",
        )))

    lines.append("\"One drink. Then the glasses do the talking.\"")
    return "\n".join(lines)


def lineup_line(story_level: int, strong: bool) -> str:
    """Femme's line while the combination is still face up."""
    if story_level >= 5:
        return _choice((
            "\"Read them. Hell does not hide the first look.\"",
            "\"Lock in, or pay me to pour again.\"",
        ))
    if strong:
        return "\"Strong night. Read carefully. I will not repeat myself.\""
    return _choice((
        "\"Look while they are honest. After that, they go dark.\"",
        "\"Three glasses. Choose with your eyes open.\"",
        "\"Change costs after the first kindness.\"",
    ))


def lock_line() -> str:
    """Femme's line when the glasses go dark."""
    return _choice((
        "\"Dark now. Drink.\"",
        "\"The courtesy ends here.\"",
        "\"Your glass. I will take one of the others.\"",
    ))


def drink_line(potency: int) -> str:
    """Femme's reaction to the glass she just drank."""
    if potency >= 9:
        return "That one burns all the way down."
    if potency >= 5:
        return "Strong enough to notice."
    if potency < 0:
        return "Cold water. A small mercy."
    return "Barely a sip."


def rule_line(rule_names: str) -> str:
    """Femme's line when she proposes a house rule."""
    return f"\"House rule. {rule_names}. Take it, or pay to hear another.\""


def explore_line(room: str) -> str:
    """Femme's line when the player stands up from the showdown."""
    if room == "restroom":
        return "\"Wash your face. The stool will still be here.\""
    if room == "chamber":
        return "\"Look, then go back. I do not keep guests.\""
    return "\"Walk. The bar is yours until you sit again.\""


def outcome_line(outcome: str, overkill: bool = False) -> str:
    """Femme's line when a showdown ends."""
    if outcome == "draw":
        return "\"Neither of us falls. I pour it again.\""
    if outcome == "player_bust":
        return "\"The glass won. The restroom is that way.\""
    if outcome == "femme_bust" and overkill:
        return "\"That was past my Limit. Do not look so pleased.\""
    if outcome == "femme_bust":
        return "\"My Limit broke. Take the coins. I need the room.\""
    return ""


def blocked_stool(reason: str) -> str:
    """Femme's refusal when the stool will not start a showdown."""
    refusals = {
        "silver": "\"Not yet. The Silver Soul is still in the mirror.\"",
        "golden": "\"Not yet. The Golden Soul is still in the mirror.\"",
        "ending": "\"This night has already chosen. Sit with that.\"",
    }
    return refusals.get(reason, "\"Not yet.\"")


def door_prompt(fragment: bool, close_ready: bool = False) -> str:
    """Femme's line at the Level 3 door."""
    if close_ready and fragment:
        return "Femme watches from the bar.\n\"You have the third key. Keep going, or close Hell.\""
    if close_ready:
        return "Femme watches from the bar.\n\"Keep going, or try to close Hell. The third key is still missing.\""
    if fragment:
        return "Femme watches from the bar.\n\"You have the third key. Keep going, or open the door.\""
    return "Femme watches from the bar.\n\"Keep going, or open the door. The third key is still missing.\""


def final_prompt() -> str:
    """Femme's line before the last glasses of the story."""
    return "\"Two glasses remain. Close Hell, or keep the toast going.\""

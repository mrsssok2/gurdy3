"""Goal role (fix 7 after blind VLN v2, INC-20261201-06; flag VLNPlanner.goal_role / validate(goal_role=True), default OFF).

The validator checked that every object / room the user named is in the plan, but not WHICH of them is the goal. In blind v2
"go to the red drum, passing the blue box" came back from the model as pass red barrel + pass blue box; the final-pass repair
turned the LAST step (the via landmark) into the stop, the robot walked there, and the arrival check (correctly, against the
PLAN) said "I'm at the blue box": an arrival claim for a place the user did not ask for.

stated_goal(text, world): the destination the text states with a goal verb, by code -- the first object / room named after the
LAST goal verb ("go to", "head to", "make your way to", "on your way to", "stop near", "end up at", ...). None when the text
states no goal this way (then no check: the old behaviour). goal_ok(steps, goal, world): the plan's final step targets it.
"""
from __future__ import annotations

import re

from .plan import WORDS, COLOURS, _room_word_re

_TO = r"(?:to|towards?|into|in\s+to|inside)"
GOAL_VERB = re.compile(
    r"\b(?:(?:go|walk|head|move|navigate|drive|get|come|run|travel|proceed|return|go\s+back|make\s+your\s+way|find\s+your\s+way|"
    r"take\s+me|bring\s+me|lead\s+me|guide\s+me|show\s+me\s+the\s+way)\s+(?:over\s+|back\s+|straight\s+|all\s+the\s+way\s+)?" + _TO +
    r"|on\s+(?:your|the)\s+way\s+" + _TO +
    r"|(?:stop|wait|stand|park|halt|end\s+up|finish)\s+(?:at|by|near|next\s+to|beside|close\s+to|in\s+front\s+of|behind|in|inside)"
    r"|reach|approach|enter)\b", re.I)


SEQUENCE = re.compile(r"\b(?:then|after\s+that|afterwards|next(?!\s+to)|and\s+finally|finally)\b", re.I)


def _first_target(s: str, world) -> dict | None:
    """The first object (with its colour word) or room named in s."""
    names = getattr(world, "names", None) or {}
    best = None
    for m in re.finditer(r"[a-z]+", s.lower()):
        c = WORDS.get(m.group(0))
        if c is None:
            continue
        ref = {"class": c}
        before = re.findall(r"[a-z]+", s.lower()[:m.start()])[-3:]
        for w in reversed(before):
            if w in COLOURS:
                ref["color"] = "grey" if w == "gray" else w
                break
            if WORDS.get(w):
                break
        best = (m.start(), {"object": ref})
        break
    rm = re.search(_room_word_re(names), s, re.I)
    if rm and (best is None or rm.start() < best[0]):
        from .plan import rooms_said
        r = rooms_said(rm.group(0), world)
        if r:
            from .plan import _canon_room
            return {"room": _canon_room(r[0], world) or r[0]}
    return None if best is None else best[1]


def stated_goal(text: str, world) -> dict | None:
    from .plan import avoid_re
    t = avoid_re(getattr(world, "names", None) or {}).sub(" , ", text)      # an avoided room is never the goal
    ms = list(GOAL_VERB.finditer(t))
    for m in reversed(ms):                                    # the LAST goal verb that names something
        g = _first_target(t[m.end():], world)
        if g is not None:
            if SEQUENCE.search(t[m.end():]):                  # "go to room B, then room D": a later step without a goal verb
                return None                                   # may be the goal -> no check (old behaviour)
            return g
    return None


def _refs(target):
    if isinstance(target, dict):
        if "class" in target:
            yield target
        for v in target.values():
            yield from _refs(v)
    elif isinstance(target, list):
        for v in target:
            yield from _refs(v)


def goal_ok(steps: list, goal: dict | None, canon_room) -> bool:
    """True when there is no stated goal, or the plan's final step targets it (room: same room, also a room_with / object in that
    room is NOT accepted as the room; object: a ref of the same class, and the same colour when the user said one)."""
    if goal is None or not steps:
        return True
    last = steps[-1].get("target") or {}
    if "room" in goal:
        return "room" in last and canon_room(last["room"]) == goal["room"]
    want = goal["object"]
    for r in _refs({k: v for k, v in last.items() if k != "room"}):
        if r.get("class") == want["class"] and (not want.get("color") or r.get("color") == want["color"]):
            return True
    return False

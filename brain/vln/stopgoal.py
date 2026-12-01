"""Fix 1 after blind VLN v1 (INC-20261201-01): "stop near the barrel" is a GOAL, not an emergency stop.

The agent's e-stop fast path (brain/agent/stopwords.is_estop_phrase) takes any text with "stop" and <= 6 words as a stop. With
`Agent.stop_goal` ON (default off) and VLN on, a text is exempt from that fast path only when ALL hold:
  * it starts with a stop verb directly followed by a place preposition ("stop near / next to / at / beside / between / in
    front of / behind / left of / in ..."),
  * what follows names a detector class word (brain/vln/plan.WORDS, or a multi-word class name) or a room ("room C", a room
    name from the map),
  * no negation, no "emergency", no "at once / now / here / there / it / all / everything / me / you",
  * the robot is IDLE (checked by the agent: while a task runs, every stop phrase still stops at once).
Voice / web e-stop paths that call is_estop_phrase directly are NOT changed (they still stop: the safe side).
"""
from __future__ import annotations

import re

from .plan import CLASSES, WORDS

_PREP = (r"(?:right\s+|just\s+)?(?:near(?:\s+to)?|next\s+to|beside|by|at|close\s+to|in\s+front\s+of|behind|between|"
         r"(?:to\s+|on\s+)?the\s+(?:left|right)(?:\s+side)?\s+of|(?:left|right)\s+of|in|inside)")
_STOP_GOAL = re.compile(r"^\W*(?:please\s+)?(?:stop|halt|park|wait|end\s+up)\s+" + _PREP + r"\s+(?P<rest>.+?)\W*$", re.I)
_BLOCK = re.compile(r"\b(?:emergency|e-?stop|don'?t|do\s+not|never|not|once|now|immediately|here|there|it|all|everything|me|you|"
                    r"yourself|place|moving|walking)\b", re.I)
_PHRASES = tuple(c.replace("_", " ") for c in CLASSES if "_" in c)


def is_stop_goal(text: str, room_names=()) -> bool:
    m = _STOP_GOAL.match(text.strip())
    if not m or _BLOCK.search(text):
        return False
    rest = m.group("rest").lower()
    toks = re.findall(r"[a-z]+", rest)
    if any(t in WORDS for t in toks) or any(p in rest for p in _PHRASES):
        return True
    if re.search(r"\broom\s+[a-z]\b", rest):
        return True
    return any(re.search(rf"\b{re.escape(str(n).lower())}\b", rest) for n in room_names or ())

"""Fix 4 after blind VLN v1 (INC-20261201-04): one answer code for every refusal layer.

The VLN planner answers with codes (brain/vln/plan.py). Other agent layers refuse in words only, with a verdict rule:
"go to room F" is refused by the agent's unknown-room guard BEFORE VLN ("There is no room F ..."), so an evaluation that reads
codes only from the VLN plan saw no code. `code_of(verdicts)` maps those rules to the same codes; the VLN eval uses it only with
its `codes_from_verdicts` flag (default off: frozen results are never re-scored). Meanings: docs/vln_answer_codes.md.
"""
from __future__ import annotations

RULE_TO_CODE = {
    "unknown_room": "UNKNOWN_ROOM",            # rooms.unknown_room_message: a room letter / name the map does not have
    "unknown_noun": "UNKNOWN_LANDMARK",        # the agent's unknown-noun guard: a thing that is no detector class and was never seen
    "unsupported_capability": "IMPOSSIBLE",    # capabilities.py: something the robot cannot do at all
}


def code_of(verdicts) -> str | None:
    for v in verdicts or []:
        c = RULE_TO_CODE.get((v or {}).get("rule"))
        if c:
            return c
    return None

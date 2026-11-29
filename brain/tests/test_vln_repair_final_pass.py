"""Validator repair of a final 'pass' (2026-11-29, VLN step 1, option 1): both DEV models end "go to the red barrel" with a `pass`
step (28 of 30 BAD_SCHEMA rejections, docs/results/vln_planner_dev.md). Behind a default-off flag, a FINAL `pass` on one object
becomes `stop` near it -- kept only when the repaired plan is fully valid; never into a violation, never into an answer."""
import json

import pytest

from brain.eval import vln_dev as V
from brain.vln.plan import repair_final_pass, validate
from brain.vln.planner import VLNPlanner

W = V.world()                                    # lab4, all 10 objects in the map, the robot at home in room A


def go(*steps, avoid=None):
    d = {"kind": "go", "steps": [{"action": a, "target": t} for a, t in steps]}
    if avoid is not None:
        d["avoid"] = avoid
    return json.dumps(d)


RED_BARREL = {"object": {"class": "barrel", "color": "red"}}


def test_flag_off_is_unchanged():
    p = validate(go(("pass", RED_BARREL)), "go to the red barrel", W)
    assert not p.ok and p.error == "BAD_SCHEMA" and not p.repaired


def test_final_pass_on_an_object_becomes_stop_near_it():
    p = validate(go(("pass", RED_BARREL)), "go to the red barrel", W, repair_final_pass=True)
    ref = validate(go(("stop", RED_BARREL)), "go to the red barrel", W)
    assert p.ok and p.repaired and any("repaired" in n for n in p.notes)
    assert p.waypoints == ref.waypoints and p.goal == ref.goal and p.rooms == ref.rooms     # exactly the 'stop' plan


def test_only_the_final_step_and_only_object_targets():
    assert repair_final_pass({"kind": "go", "steps": [{"action": "pass", "target": {"room": "room B"}}]}) is None
    assert repair_final_pass({"kind": "go", "steps": [{"action": "pass", "target": {"room_with": {"class": "barrel"}}}]}) is None
    assert repair_final_pass({"kind": "go", "steps": [{"action": "stop", "target": RED_BARREL}]}) is None
    assert repair_final_pass({"kind": "none"}) is None and repair_final_pass("x") is None
    two = {"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "box", "color": "red"}}},
                                   {"action": "pass", "target": {"object": {"class": "barrel", "color": "blue"}}}]}
    fixed = repair_final_pass(two)
    assert [s["action"] for s in fixed["steps"]] == ["pass", "stop"] and two["steps"][1]["action"] == "pass"   # caller's dict untouched


def test_final_pass_target_in_an_avoided_room_is_still_rejected_never_a_violation():
    """'go to the red barrel but avoid the kitchen': the red barrel IS in room D (the kitchen). The repaired plan would be an
    answered IMPOSSIBLE; the repair is dropped and the ORIGINAL rejection stands (the keyword fallback then answers)."""
    text = "go to the red barrel but avoid room D"
    raw = go(("pass", RED_BARREL), avoid=["room D"])
    on = validate(raw, text, W, repair_final_pass=True)
    off = validate(raw, text, W)
    assert not on.ok and not on.repaired and on.error == off.error == "BAD_SCHEMA"
    stop = validate(go(("stop", RED_BARREL), avoid=["room D"]), text, W)
    assert stop.answered and stop.error == "IMPOSSIBLE"              # what the repair would have produced: NOT returned


@pytest.mark.parametrize("raw,text,err", [
    (go(("pass", {"object": {"class": "barrel", "color": "purple"}})), "go to the purple barrel", "BAD_SCHEMA"),   # no such object
    (go(("pass", {"object": {"class": "box"}})), "go to the box", "BAD_SCHEMA"),                                  # ambiguous
    (go(("pass", {"object": {"class": "chair"}})), "go to the red barrel", "BAD_SCHEMA"),                         # class not said
])
def test_a_repaired_plan_that_is_not_fully_valid_falls_back_to_the_original_verdict(raw, text, err):
    p = validate(raw, text, W, repair_final_pass=True)
    assert not p.ok and not p.repaired and p.error == err and not p.answered


def test_planner_counts_repairs_and_gives_the_executor_the_repaired_json():
    raw = go(("pass", RED_BARREL))
    pl = VLNPlanner(lambda system, user: raw, fallback=False)
    assert pl.repair_final_pass is False and pl.plan("go to the red barrel", W) is None        # default off: rejected
    pl.repair_final_pass = True
    p = pl.plan("go to the red barrel", W)
    assert p.ok and p.repaired and pl.repaired == 1
    assert pl.last_raw_model == raw and json.loads(pl.last_raw)["steps"][-1]["action"] == "stop"
    assert validate(pl.last_raw, "go to the red barrel", W).ok                                # an executor re-plan validates


def test_with_fallback_an_avoided_room_case_still_reaches_the_keyword_parser():
    text = "go to the red barrel but avoid room D"
    pl = VLNPlanner(lambda system, user: go(("pass", RED_BARREL), avoid=["room D"]))
    pl.repair_final_pass = True
    p = pl.plan(text, W)
    assert pl.repaired == 0 and pl.keyword_used == 1 and p is not None and p.source == "keyword"
    assert not p.ok and p.answered and p.error == "IMPOSSIBLE"                             # the honest answer, from the keyword parser


def test_dev_eval_and_runtime_flags_exist():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    assert "--repair-final-pass" in (root / "brain/eval/vln_dev.py").read_text()
    assert "--repair-final-pass" in (root / "brain/ros/vln_eval_runner.py").read_text()
    assert "--vln-repair-final-pass" in (root / "brain/ros/run_text.py").read_text()
    sh = (root / "scripts/vln_eval.sh").read_text()
    assert '[ "${REPAIR_FINAL_PASS:-0}" = 1 ] && OLLAMA_ARG="$OLLAMA_ARG --repair-final-pass"' in sh

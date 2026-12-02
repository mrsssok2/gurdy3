"""Fix 12 `loose_target` (INC-20261202-03, user-approved 2026-12-02): the Ollama JSON schema constrains only the plan's OUTER shape;
`target` is a plain object (the validator checks every target as before). Default OFF: the frozen schema is byte-identical."""
import json

from brain.eval.vln_hook import FIXES
from brain.ros.vln_eval_runner import VLN_FIXES
from brain.vln import planner as P
from brain.vln.world import VLNWorld


def _target(s):
    return s["properties"]["steps"]["items"]["properties"]["target"]


def test_default_schema_unchanged():
    assert P.vln_json_schema() == P.vln_json_schema(False) == P.vln_json_schema(False, False)
    assert "anyOf" in _target(P.vln_json_schema())


def test_loose_target_is_a_plain_object_outer_shape_kept():
    s = P.vln_json_schema(loose_target=True)
    assert _target(s) == {"type": "object"}
    d = P.vln_json_schema()
    assert s["properties"]["kind"] == d["properties"]["kind"] and s["required"] == d["required"]
    st, dt = s["properties"]["steps"], d["properties"]["steps"]
    assert {k: v for k, v in st.items() if k != "items"} == {k: v for k, v in dt.items() if k != "items"}
    assert st["items"]["properties"]["action"] == dt["items"]["properties"]["action"]
    rf = P.vln_json_schema(route_final=True, loose_target=True)
    assert rf["properties"]["final"]["properties"]["target"] == {"type": "object"}
    assert rf["properties"]["route"]["items"]["properties"]["target"] == {"type": "object"}


def test_flag_default_off_and_registered():
    assert P.VLNPlanner(False).loose_target is False
    assert "loose_target" in FIXES and "loose_target" in VLN_FIXES


def test_flag_reaches_the_client_per_call():
    seen = []

    class FakeLLM:
        route_final = False
        loose_target = False

        def __call__(self, system, user):
            seen.append(self.loose_target)
            return json.dumps({"kind": "go", "steps": [{"action": "stop", "target": {"relation": "behind", "of": [{"class": "mannequin"}]}}]})
    pl = P.VLNPlanner(FakeLLM(), fallback=False)
    w = VLNWorld.lab4()
    pl.plan("stand behind the mannequin", w)
    pl.loose_target = True
    pl.plan("stand behind the mannequin", w)
    assert seen == [False, True]


def test_ollama_body_uses_the_flag():
    llm = P._ollama_vln("m")
    assert _target(llm.body("s", "u")["format"]) != {"type": "object"}
    llm.loose_target = True
    assert _target(llm.body("s", "u")["format"]) == {"type": "object"}

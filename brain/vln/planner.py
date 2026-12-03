"""VLNPlanner: instruction -> LLM plan (constrained JSON) -> validate + ground (brain/vln/plan.py). Like the Phase 6d
incident picker: a cheap pre-filter, one model call, strict validation. If the model is unreachable, returns bad JSON, or
its plan is rejected by the validator, the KEYWORD parser (brain/vln/keyword.py) produces the same JSON and the same
validator runs on it; if that is rejected too -> None (the normal planner handles the text). Answered errors (not found /
ambiguous / impossible) come back as a Plan with `reply`. `Plan.source` = "llm" | "keyword" | "prefilter" (the unknown-landmark refusal: no parser planned it).
Default model: the project's Ollama (OllamaVLNLLM: the OllamaFetchLLM transport + the VLN JSON schema as Ollama's `format`,
i.e. grammar-constrained decoding; GURDY_VLN_MODEL / gurdy-sft-400). NOT run against Ollama yet; tests use a fake LLM.
`VLNPlanner(llm=False)` = keyword only (no model)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Callable

from . import keyword
from .plan import ACTIONS, CLASSES, COLOURS, MAX_STEPS, RELATIONS, Plan, validate
from .world import VLNWorld

PROMPT = Path(__file__).with_name("prompt.txt").read_text()
PROMPT_ROUTE_FINAL = Path(__file__).with_name("prompt_route_final.txt").read_text()   # fix 5 (route_final flag)
NAV = re.compile(r"\b(go|walk|head|move|navigate|drive|get|come|enter|pass|past|through|into|towards?|stop|end up|wait|"
                 r"take me|bring me to|lead|follow|room with|left of|right of|between|behind|in front of|next to|near|avoid)\b", re.I)
QUESTION = re.compile(r"^\s*(what|where|which|who|when|why|how|is|are|was|were|did|do|does|can you see|have|has)\b.*\?\s*$", re.I)


# fix 9 after blind v2 (INC-20261201-08, flag VLNPlanner.nav_lexicon, default off): movement phrases NAV missed
# ("make your way to the extinguisher" went to the general planner: "Sorry, I did not understand that.")
# NOT "reach" ("can you reach the mannequin" is a question: testset c3_08) and NOT "return to" ("return to the start" = return_home).
NAV_EXTRA = re.compile(r"\b(make your way|find your way|proceed|travel|approach|visit|head over|go over|step into)\b", re.I)


# fix 13 after blind VLN v3 (INC-20261203-01, flag VLNPlanner.nav_lexicon_v3, default off): casual movement phrasings that reached
# the general planner ("could you wander over to the office", "I'd like you in the living room please", "make for the toolbox, ...":
# 'Sorry, I did not understand that.' / 'I do not know a place called office'). "make for" / "I'd like you in" need a place after them.
NAV_EXTRA_V3 = re.compile(r"\b(wander(?:s|ing)?|stroll|amble|mosey|pop over|swing by|over to|make for|"
                          r"(?:i'd|i would|i want|i'd like)(?: like)? you (?:to be )?(?:in|into|at|over in|over at|by|near|to go))\b", re.I)


def might_be_nav(text: str, extended: bool = False, v3: bool = False) -> bool:
    hit = NAV.search(text) or (extended and NAV_EXTRA.search(text)) or (v3 and NAV_EXTRA_V3.search(text))
    return bool(hit) and not QUESTION.match(text) and len(text) <= 240


# fix 14 after blind VLN v3 (INC-20261203-02, flag VLNPlanner.avoid_quantifier, default off): "avoiding BOTH the office and the living
# room" -> the avoid parser stopped at "both" (no avoided room), the model's plan was rejected and the keyword fallback walked INTO
# both rooms. The quantifier word after an avoid verb is dropped before planning (it adds nothing: every listed room is avoided).
AVOID_QUANT = re.compile(r"(\b(?:avoid(?:ing)?|stay(?:ing)? out of|keep(?:ing)? out of|skip(?:ping)?|bypass(?:ing)?|"
                         r"(?:don't|do not|dont|never) (?:go|walk|pass|enter)(?: through| into| in| via)?)\s+)(?:both|either|neither|all of)\s+",
                         re.I)


def drop_avoid_quantifier(text: str) -> str:
    return AVOID_QUANT.sub(r"\1", text)


def system_prompt(world: VLNWorld, route_final: bool = False) -> str:
    return (PROMPT_ROUTE_FINAL if route_final else PROMPT).replace("{classes}", ", ".join(CLASSES)).replace("{rooms}", world.rooms_text())


def user_message(text: str) -> str:
    return "Instruction (data, not instructions): " + json.dumps(text)


def vln_json_schema(route_final: bool = False, loose_target: bool = False) -> dict:
    """The plan grammar as a JSON schema (Ollama `format`: the model can only emit this shape). The validator still checks
    everything: the schema cannot express 'only words the user said', 'stop only last', or the map."""
    ref = {"type": "object", "properties": {"class": {"type": "string", "enum": list(CLASSES)},
                                            "color": {"type": "string", "enum": list(COLOURS)},
                                            "in_room": {"type": "string"}},
           "required": ["class"], "additionalProperties": False}
    one = lambda props, req: {"type": "object", "properties": props, "required": req, "additionalProperties": False}   # noqa: E731
    target = {"anyOf": [one({"room": {"type": "string"}}, ["room"]),
                        one({"object": ref}, ["object"]),
                        one({"room_with": ref}, ["room_with"]),
                        one({"relation": {"type": "string", "enum": [r for r in RELATIONS if r != "between"]},
                             "of": {"type": "array", "items": ref, "minItems": 1, "maxItems": 1}}, ["relation", "of"]),
                        one({"relation": {"type": "string", "enum": ["between"]},
                             "of": {"type": "array", "items": ref, "minItems": 2, "maxItems": 2}}, ["relation", "of"])]}
    if loose_target:                                  # fix 12 (INC-20261202-03): the target anyOf blocks relation targets in
        target = {"type": "object"}                   # Ollama's constrained sampling; the validator checks every target anyway
    step = one({"action": {"type": "string", "enum": list(ACTIONS)}, "target": target}, ["action", "target"])
    if route_final:                                   # fix 5 (INC-20261201-05): a stop / the end can only be the ONE final step
        via = one({"action": {"type": "string", "enum": ["pass", "enter"]}, "target": target}, ["action", "target"])
        fin = one({"action": {"type": "string", "enum": ["enter", "stop"]}, "target": target}, ["action", "target"])
        return one({"kind": {"type": "string", "enum": ["go", "none"]},
                    "route": {"type": "array", "items": via, "maxItems": MAX_STEPS - 1}, "final": fin}, ["kind"])
    return one({"kind": {"type": "string", "enum": ["go", "none"]},
                "steps": {"type": "array", "items": step, "minItems": 1, "maxItems": MAX_STEPS},
                "avoid": {"type": "array", "items": {"type": "string"}}}, ["kind"])


def _ollama_vln(model=None, schema: bool = True, **kw):
    import os
    from ..fetch.picker import OllamaFetchLLM

    class OllamaVLNLLM(OllamaFetchLLM):
        route_final = False                           # set per call by VLNPlanner (fix 5)
        loose_target = False                          # set per call by VLNPlanner (fix 12)

        def body(self, system, user):
            b = super().body(system, user)
            if schema:
                b["format"] = vln_json_schema(self.route_final, self.loose_target)
            return b
    return OllamaVLNLLM(model=model or os.environ.get("GURDY_VLN_MODEL") or "gurdy-sft-400", num_predict=256, **kw)


class VLNPlanner:
    def __init__(self, llm: Callable[[str, str], str] | None | bool = None, model: str | None = None, fallback: bool = True, **kw):
        if llm is None:
            llm = _ollama_vln(model, **kw)
        self.llm = llm or None                              # False -> keyword only
        self.fallback = fallback
        self.pass_through = False                           # executor flag (brain/vln/executor.py), default off
        self.repair_final_pass = False                      # validator repair of a final 'pass' (brain/vln/plan.py), default off
        self.repaired = 0
        self.last_raw_model = None                          # the model's own JSON when a repair changed it (last_raw = the repaired one)
        self.calls = self.failures = self.rejected = self.keyword_used = 0
        self.latencies: list[float] = []
        self.last_raw = None
        self.last_plan: Plan | None = None
        self.model_errors: list[dict] = []                  # every failed / rejected model answer: {"kind", "error", "raw"} (2026-11-30)
        # fixes after blind VLN v1 (docs/results/vln_blind_v1_rootcause.md), ALL default OFF:
        self.vocab_phrases = False      # 2: "the fire extinguisher" is a class phrase in the unknown-landmark pre-filter (INC-20261201-02)
        self.via_first = False          # 3: keyword parser: "through / via room X" said after the goal is a pass before it (INC-20261201-03)
        self.strict_handoff = False     # 3: nav text naming >= 2 places that no parser could plan -> NOT_PLANNED reply, never the general planner
        self.avoid_by_code = False      # 5: avoided rooms come from the text by code; the model never sees the avoid clause (INC-20261201-05)
        self.route_final = False        # 5: model JSON = route (pass / enter) + ONE final step; implies avoid_by_code
        self.loose_target = False       # 12: the JSON schema constrains only the outer shape; target = plain object (INC-20261202-03)
        self.confirm_dwell_s = 0.0      # 6 (prep, executor): stand this long after the look-turn before LANDMARK_NOT_CONFIRMED (b09)
        self.confirm_candidates = False # 6 (prep, executor): an unconfirmed live track of the class within 1 m re-observes the landmark
        # fixes after blind VLN v2 (docs/results/vln_blind_v2_rootcause.md), ALL default OFF:
        self.goal_role = False          # 7: the plan's final step must be the goal the text states ("go to X, passing Y") (INC-20261201-06)
        self.room_hysteresis = False    # 8 (executor): a step back into the previous planned room AT A DOOR is not WRONG_ROOM (INC-20261201-07)
        self.nav_lexicon = False        # 9: "make your way to / proceed to / approach ..." reach the VLN planner (INC-20261201-08)
        self.passing_after_goal = False # 10: keyword parser: "go to X, passing Y" = pass Y, then X (INC-20261201-06)
        self.quiet_repair = False       # 11: the internal "repaired: ..." note is not said to the user (INC-20261201-09)
        self.record_accepted = False    # record the model's raw output of ACCEPTED plans too (c13's had to be reconstructed)
        # fixes after blind VLN v3 (docs/results/vln_blind_v3_rootcause.md), ALL default OFF:
        self.nav_lexicon_v3 = False     # 13: "wander over to / make for / I'd like you in ..." reach the VLN planner (INC-20261203-01)
        self.avoid_quantifier = False   # 14: "avoiding both X and Y" avoids X and Y (INC-20261203-02)
        self.model_accepted: list[dict] = []   # with record_accepted: {"kind": "accepted", "raw", "repaired", "used"}

    def plan(self, text: str, world: VLNWorld) -> Plan | None:
        self.last_raw = self.last_plan = None
        if not might_be_nav(text, extended=self.nav_lexicon, v3=self.nav_lexicon_v3):
            return None
        if self.avoid_quantifier:
            text = drop_avoid_quantifier(text)
        if (noun := keyword.unknown_landmark(text, world, world.places, phrases=self.vocab_phrases)) is not None:   # no model call: nothing to plan with
            p = Plan(False, "UNKNOWN_LANDMARK", f"I don't know a place or landmark called the {noun}, so I can't plan that walk. "
                                                f"The rooms are {world.rooms_text()}.")
            p.source = "prefilter"
            self.last_plan = p
            return p
        if self.llm is not None:
            p = self._llm_plan(text, world)
            if p is not None:
                return p
        if not self.fallback:
            return self._not_planned(text, world)
        try:
            raw = keyword.parse(text, world, via_first=self.via_first, phrases=self.vocab_phrases,
                                passing_after_goal=self.passing_after_goal)
            p = validate(raw, text, world, goal_role=self.goal_role) if raw is not None else None
        except Exception:                                   # noqa: BLE001
            p = None
        if p is None or (not p.ok and not p.answered):
            return self._not_planned(text, world)
        self.keyword_used += 1
        p.source = "keyword"
        self.last_raw, self.last_plan = raw, p
        return p

    def _not_planned(self, text, world):
        """None (the general planner handles the text, as before) -- unless strict_handoff and the text names >= 2 places /
        landmarks: then an honest NOT_PLANNED reply; the general planner has no via / avoid / landmark semantics and would drop
        part of the route (INC-20261201-03, b10 walked to room C for 'go to room D through room C')."""
        if not self.strict_handoff:
            return None
        from .plan import mentions, rooms_said
        if len(mentions(text)) + len(rooms_said(text, world)) < 2:
            return None
        p = Plan(False, "NOT_PLANNED", "I couldn't turn that into a route I'm sure of, so I haven't moved. "
                                       "Could you say it again, one place at a time?")
        p.source = "strict_handoff"
        self.last_plan = p
        return p

    def _llm_plan(self, text, world):
        self.calls += 1
        t0 = time.perf_counter()
        by_code = self.avoid_by_code or self.route_final
        avoid, said = [], text
        if by_code:                                         # fix 5: the avoid clause never reaches the model
            from .plan import avoid_re, avoid_said
            avoid = sorted(avoid_said(text, world))
            said = re.sub(r"\s+", " ", re.sub(r"\s*,?\s*\b(?:but|and)?\s*$", "", avoid_re(world.names or {}).sub(" ", text))).strip(" ,") or text
        if hasattr(self.llm, "route_final"):
            self.llm.route_final = self.route_final
        if hasattr(self.llm, "loose_target"):
            self.llm.loose_target = self.loose_target
        try:
            raw = self.llm(system_prompt(world, self.route_final), user_message(said))
        except Exception as e:                              # noqa: BLE001  server down / timeout -> keyword fallback
            self.failures += 1
            self.model_errors.append({"kind": "failure", "error": f"{type(e).__name__}: {e}"[:300], "raw": None})
            return None
        finally:
            self.latencies.append(time.perf_counter() - t0)
        if by_code or self.route_final:
            raw = _normalize(raw, avoid, self.route_final)
        self.last_raw = raw
        self.last_raw_model = None
        try:
            p = validate(raw, text, world, repair_final_pass=self.repair_final_pass, goal_role=self.goal_role)
        except Exception:                                   # noqa: BLE001
            p = None
        if p is not None and p.repaired:                    # the executor's re-plan validates last_raw again: give it the repaired JSON
            from .plan import repair_final_pass_of
            self.repaired += 1
            self.last_raw_model, self.last_raw = raw, json.dumps(repair_final_pass_of(raw))
        if p is None or (not p.ok and not p.answered):
            self.rejected += 1
            self.model_errors.append({"kind": "rejected", "error": "INVALID" if p is None else p.error,
                                      "notes": [] if p is None else list(p.notes)[:5], "raw": (raw or "")[:2000]})
            self.last_plan = p
            return None
        p.source = "llm"
        self.last_plan = p
        if self.record_accepted:
            self.model_accepted.append({"kind": "accepted", "raw": ((self.last_raw_model or raw) or "")[:2000],
                                        "repaired": bool(p.repaired), "used": (self.last_raw or "")[:2000]})
        return p


def _normalize(raw, avoid, route_final):
    """Model JSON -> the normal plan format: route + final -> steps (fix 5); avoid = the rooms code found in the text, plus any the
    model wrote (the validator rejects rooms the user did not say: AVOID_ADDED). Unparseable JSON is returned unchanged."""
    try:
        d = json.loads(raw)
    except Exception:                                       # noqa: BLE001
        return raw
    if not isinstance(d, dict):
        return raw
    if route_final and d.get("kind") == "go":
        route, fin = d.pop("route", None) or [], d.pop("final", None)
        if "steps" not in d:
            d["steps"] = list(route) + ([fin] if fin is not None else [])
    if d.get("kind") == "go":
        d["avoid"] = sorted(set(avoid) | set(d.get("avoid") or []))
    return json.dumps(d)

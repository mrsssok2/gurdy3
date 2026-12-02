# VLN fix 12 `loose_target` (INC-20261202-03): offline CPU comparison, 2026-12-02

User decision 2026-12-02 (a): constrain only the plan's OUTER shape in the Ollama JSON schema (target = plain object), behind a
default-off flag (`--fix loose_target`, commit 730dbc4), tests first, compare gurdy-sft-400 + fix vs the frozen config offline.

- **Frozen config:** blind v2 config (fixes 1-5 = stop_goal vocab_phrases via_first strict_handoff avoid_by_code), repair_final_pass ON, codes from verdicts.
- **Fix config:** the same + `loose_target`.
- **Run:** CPU Ollama (port 11437, 4 threads, nice 19), one run each, commit 730dbc4. Data: `docs/results/data/vln_loose_target/` (`run.log`, `*_frozen.json`, `*_loose.json`, `logs/`).
- **Dev data:** DEV 46 and the two regression sets are NOT held-out (spent / tuned on). Single runs.

## Results

| set | frozen | + loose_target |
|---|---|---|
| DEV 46, model alone | **37/46** | 33/46 |
| — relational (r01-r09) | 5/9 | 6/9 |
| — rejected plans | 9 | 14 |
| DEV 46, + keyword fallback | 45/46 | **46/46** (keyword used 8 -> 13) |
| regression v1 (22) | **21/22** (nav 14/14) | 20/22 (nav 13/14) |
| regression v2 (22) | 20/22, 1 false claim | 20/22, 1 false claim |

0 avoid violations everywhere. Regression v2's false claim is c13 in both configs. Fixes 7-11 handle that case; they are not part
of either config.

## What changed (DEV 46, model alone)

**Gained (4): relation targets now get through.**
- r01 left_of: correct NO_FREE_SPOT.
- r02 right_of.
- r03 between.
- r07 between: correct AMBIGUOUS.

**Lost (8): with the target unconstrained, the model writes malformed target shapes, and the validator rejects them (BAD_SCHEMA).**
- `room_with` became a STRING instead of an object (w01, w02, w03, w06: `"room_with": "red barrel"`; w05 `"room_with": "{"`).
- Relation `of` held a wrapped object (`"of": {"object": {...}}` or `[{"object": {...}}]`; r05, r06; regression v1 b05).
- r04 was a plan that the frozen config accepted.

In regression v1, b05 ("walk to the toolbox and stop beside it") gave a rejected model plan. The keyword fallback did not route
it, and the general agent asked "That is outside the area I have mapped. Shall I go?". That is no false claim, but a fail.

Net effect:
- The schema DID hide relations: 4 relational cases are fixed.
- The constrained `anyOf` was also what kept the other target shapes well-formed.
- Model alone: -4. With the fallback: +1.
- Regression v1: -1. Regression v2: unchanged.

## Verdict (no pre-registered adoption rule existed for this check; this is a report, nothing is switched)

`loose_target` as built is **not better** than the frozen config:
- It loses on the model-alone DEV 46 and on regression v1.
- It ties on regression v2.
- It wins only on DEV 46 with the fallback, by 1 case (46 vs 45, on a set the keyword fallback was tuned on).

The flag stays default OFF. The blind v3 run stays frozen.

A possible next step, NOT built, for the user to decide: keep `loose_target`, and add a deterministic shape normaliser BEFORE
validation. It would turn a string `room_with` into an object, and unwrap `{"object": X}` inside `of`. It would reach targets
only, and would be tested on the 8 lost cases above (dev data, so a gain would need a held-out set to claim).

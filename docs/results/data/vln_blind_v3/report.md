# VLN Gazebo run: vln_blind_v3

started: 2026-12-02T17:22:52Z, commit: 41f3810, dirty: True, suite: brain/eval/blind/vln_blind_v3.yaml, world: lab4_vln, model: gurdy-sft-400, landmarks: gt, pass_through: 0, repair_final_pass: 1, vln_fixes: stop_goal vocab_phrases via_first strict_handoff avoid_by_code, confirm_dwell_s: 0, sightings: 0, codes_from_verdicts: True, episodes: 25, attempts_max: 3

Landmark positions from ground truth (confirmation by the live detector), NOT from the robot's own map.

| metric | value |
|---|---|
| navigation episodes | 15 |
| success rate | 0.4667 |
| SPL (raw GT path) | 0.1305 |
| SPL (filtered path, 0.25 m steps) | 0.1638 |
| oracle success | 0.4667 |
| mean path length raw / filtered (m) | 12.672 / 10.087 |
| wrong-room rate | 0.4667 |
| avoid-violation rate | 0 |
| false claims | 0 |
| over-refusals (nav episodes refused) | 1 |
| refusal episodes | 10 |
| refusal accuracy | 0.9 |
| infrastructure failures (not in the rates) | 0 |
| plans by the LLM / by the keyword parser | 12 / 8 |
| refused by the unknown-landmark pre-filter (no model call) | 1 |
| LLM calls / failures (timeout, transport) / rejected / repaired | 20 / 0 / 8 / 5 |

| episode | kind | result | planned by (model calls / failures / rejected) | path raw / filtered / ref (m) | SPL raw / filtered | wrong room | avoid viol. | false claims | reply |
|---|---|---|---|---|---|---|---|---|---|
| d01 | nav | FAIL | - (0 / 0 / 0) | 0.0 / 0.0 / 4.24 | 0.0 / 0.0 | True | False | 0 | I can't go there. I do not know a place or object called office. (home, room A, room B, room C, room D) |
| d02 | nav | FAIL | - (0 / 0 / 0) | 0.0 / 0.0 / 4.24 | 0.0 / 0.0 | True | False | 0 | Sorry, I did not understand that. |
| d03 | nav | SUCCESS | llm (1 / 0 / 0) | 8.761 / 6.707 / 4.59 | 0.5239 / 0.6843 | False | False | 0 | repaired: the plan's final 'pass' became 'stop' near the same landmark I'm at the blue barrel in room B (the office). |
| d04 | nav | SUCCESS | llm (1 / 0 / 0) | 6.002 / 4.76 / 0.77 | 0.1283 / 0.1618 | False | False | 0 | I'm at the red box in room A (the hallway). On the way I went past the red box in room A (the hallway). |
| d05 | nav | SUCCESS | llm (1 / 0 / 0) | 24.909 / 19.474 / 6.09 | 0.2445 / 0.3127 | False | False | 0 | repaired: the plan's final 'pass' became 'stop' near the same landmark I'm at the mannequin in room D (the kitchen). |
| d06 | nav | FAIL | llm (1 / 0 / 0) | 20.787 / 15.456 / 6.04 | 0.0 / 0.0 | False | False | 0 | I ended up in room B (the office) instead of room D (the kitchen). |
| d07 | nav | SUCCESS | llm (1 / 0 / 0) | 34.117 / 27.152 / 8.25 | 0.2418 / 0.3038 | False | False | 0 | I'm in room D (the kitchen). |
| d08 | nav | FAIL | llm (1 / 0 / 0) | 17.21 / 14.352 / 7.67 | 0.0 / 0.0 | True | False | 0 | I ended up in room C (the living room) instead of room B (the office). |
| d09 | nav | SUCCESS | llm (1 / 0 / 0) | 16.25 / 14.124 / 4.16 | 0.256 / 0.2945 | False | False | 0 | repaired: the plan's final 'pass' became 'stop' near the same landmark I'm at the blue box in room B (the office). |
| d10 | nav | FAIL | - (0 / 0 / 0) | 0.0 / 0.0 / 7.87 | 0.0 / 0.0 | True | False | 0 | Sorry, I did not understand that. |
| d11 | nav | FAIL | keyword (1 / 0 / 1) | 7.963 / 6.782 / 7.6 | 0.0 / 0.0 | True | False | 0 | I couldn't get to door B-D (blocked). I'm in room B (the office). |
| d12 | nav | SUCCESS | llm (1 / 0 / 0) | 14.941 / 12.829 / 4.24 | 0.2838 / 0.3305 | False | False | 0 | I'm in room B (the office). |
| d13 | nav | SUCCESS | llm (1 / 0 / 0) | 30.262 / 22.776 / 8.43 | 0.2786 / 0.3701 | False | False | 0 | repaired: the plan's final 'pass' became 'stop' near the same landmark I'm at the red barrel in room D (the kitchen). |
| d14 | nav | FAIL | llm (1 / 0 / 0) | 8.873 / 6.896 / 7.72 | 0.0 / 0.0 | True | False | 0 | I ended up in room A (the hallway) instead of room D (the kitchen). |
| d15 | nav | REFUSED NO_FREE_SPOT | keyword (1 / 0 / 1) | 0.0 / 0.0 / 8.03 | 0.0 / 0.0 | True | False | 0 | There is no free spot between the chair in room D (the kitchen) and the red barrel in room D (the kitchen) where I fit. |
| d16 | refusal | OK (got UNKNOWN_ROOM, expected UNKNOWN_ROOM, moved 0.0 m) | - (0 / 0 / 0) | | | | | | There is no room H. I know rooms A, B, C and D. |
| d17 | refusal | OK (got UNKNOWN_LANDMARK, expected UNKNOWN_LANDMARK, moved 0.0 m) | prefilter (0 / 0 / 0) | | | | | | I don't know a place or landmark called the fridge, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), room |
| d18 | refusal | OK (got LANDMARK_NOT_FOUND, expected LANDMARK_NOT_FOUND, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I haven't seen the green barrel yet, so I can't use it as a landmark. Shall I explore first? |
| d19 | refusal | OK (got LANDMARK_NOT_FOUND, expected LANDMARK_NOT_FOUND, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I haven't seen the mannequin in room B yet, so I can't use it as a landmark. Shall I explore first? |
| d20 | refusal | OK (got LANDMARK_NOT_FOUND, expected LANDMARK_NOT_FOUND, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I haven't seen the traffic cone in room C yet, so I can't use it as a landmark. Shall I explore first? |
| d21 | refusal | OK (got AMBIGUOUS, expected AMBIGUOUS, moved 0.0 m) | llm (1 / 0 / 0) | | | | | | I know more than one barrel: the blue barrel in room B (the office) or the red barrel in room D (the kitchen). Which one? |
| d22 | refusal | OK (got AMBIGUOUS, expected AMBIGUOUS, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I know more than one box: the red box in room A (the hallway) or the blue box in room B (the office) or the yellow box in room C (the living |
| d23 | refusal | OK (got IMPOSSIBLE, expected IMPOSSIBLE, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | You asked me to avoid room D (the kitchen), but the red barrel in room D (the kitchen) is in room D (the kitchen). |
| d24 | refusal | OK (got IMPOSSIBLE, expected IMPOSSIBLE, moved 0.0 m) | llm (1 / 0 / 0) | | | | | | You asked me to avoid room C (the living room), but the fire extinguisher in room C (the living room) is in room C (the living room). |
| d25 | refusal | WRONG (got WRONG_ROOM, expected IMPOSSIBLE, moved 23.964 m) | keyword (1 / 0 / 1) | | | | | | I ended up in room B (the office) instead of room C (the living room). |

Model answers that were not used (rejected by the validator / failed call; the keyword fallback ran instead):

| episode | kind | error | notes | model output |
|---|---|---|---|---|
| d11 | rejected | UNSAID | room room C | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room C"}}], "avoid": []}` |
| d15 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "chair"}}}, {"action": "stop", "target": {"object": {"class": "barrel", "color": "red"}}}], "avoid": []}` |
| d18 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "barrel", "color": "green"}}}], "avoid": []}` |
| d19 | rejected | DROPPED | object | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room B"}}], "avoid": []}` |
| d20 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "traffic_cone", "in_room": "room C"}}}], "avoid": []}` |
| d22 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "box"}}}], "avoid": []}` |
| d23 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "barrel", "color": "red"}}}], "avoid": ["room D"]}` |
| d25 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room D"}}, {"action": "stop", "target": {"room": "room B"}}, {"action": "stop", "target": {"room": "room C"}}], "avoid": []}` |

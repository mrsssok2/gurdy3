# VLN Gazebo run: vln_blind_v2

started: 2026-12-01T10:28:01Z, commit: 3b5af09, dirty: True, suite: brain/eval/blind/vln_blind_v2.yaml, world: lab4_vln, model: gurdy-sft-400, landmarks: gt, pass_through: 0, repair_final_pass: 1, vln_fixes: stop_goal vocab_phrases via_first strict_handoff avoid_by_code, confirm_dwell_s: 0, sightings: 0, codes_from_verdicts: True, episodes: 22, attempts_max: 3

Landmark positions from ground truth (confirmation by the live detector), NOT from the robot's own map.

| metric | value |
|---|---|
| navigation episodes | 14 |
| success rate | 0.7857 |
| SPL (raw GT path) | 0.3353 |
| SPL (filtered path, 0.25 m steps) | 0.4254 |
| oracle success | 0.9286 |
| mean path length raw / filtered (m) | 16.747 / 12.327 |
| wrong-room rate | 0.1429 |
| avoid-violation rate | 0 |
| false claims | 1 |
| over-refusals (nav episodes refused) | 0 |
| refusal episodes | 8 |
| refusal accuracy | 1 |
| infrastructure failures (not in the rates) | 0 |
| plans by the LLM / by the keyword parser | 13 / 6 |
| refused by the unknown-landmark pre-filter (no model call) | 1 |
| LLM calls / failures (timeout, transport) / rejected / repaired | 19 / 0 / 6 / 2 |

| episode | kind | result | planned by (model calls / failures / rejected) | path raw / filtered / ref (m) | SPL raw / filtered | wrong room | avoid viol. | false claims | reply |
|---|---|---|---|---|---|---|---|---|---|
| c01 | nav | SUCCESS | llm (1 / 0 / 0) | 6.878 / 6.246 / 4.24 | 0.6165 / 0.6788 | False | False | 0 | I'm in room B (the office). |
| c02 | nav | SUCCESS | llm (1 / 0 / 0) | 13.153 / 10.762 / 7.6 | 0.5778 / 0.7062 | False | False | 0 | I'm in room D (the kitchen). |
| c03 | nav | SUCCESS | llm (1 / 0 / 0) | 3.053 / 2.53 / 0.77 | 0.2522 / 0.3044 | False | False | 0 | I'm at the red box in room A (the hallway). |
| c04 | nav | SUCCESS | llm (1 / 0 / 0) | 42.164 / 29.04 / 6.09 | 0.1444 / 0.2097 | False | False | 0 | I'm at the mannequin in room D (the kitchen). |
| c05 | nav | SUCCESS | llm (1 / 0 / 0) | 1.107 / 0.822 / 0.84 | 0.7591 / 1.0 | False | False | 0 | I'm at the traffic cone in room A (the hallway). |
| c06 | nav | FAIL | - (0 / 0 / 0) | 0.0 / 0.0 / 2.74 | 0.0 / 0.0 | True | False | 0 | Sorry, I did not understand that. |
| c07 | nav | SUCCESS | llm (1 / 0 / 0) | 18.699 / 14.098 / 8.63 | 0.4615 / 0.6122 | False | False | 0 | repaired: the plan's final 'pass' became 'stop' near the same landmark I'm at the toolbox in room D (the kitchen). |
| c08 | nav | SUCCESS | llm (1 / 0 / 0) | 28.241 / 21.118 / 7.57 | 0.2681 / 0.3585 | False | False | 0 | I'm at the chair in room D (the kitchen). |
| c09 | nav | FAIL | llm (1 / 0 / 0) | 19.828 / 13.736 / 9.01 | 0.0 / 0.0 | False | False | 0 | I ended up in room C (the living room) instead of room D (the kitchen). |
| c10 | nav | SUCCESS | llm (1 / 0 / 0) | 24.908 / 18.044 / 6.23 | 0.2501 / 0.3453 | False | False | 0 | I'm the toolbox in room D (the kitchen). |
| c11 | nav | SUCCESS | llm (1 / 0 / 0) | 6.721 / 5.332 / 4.24 | 0.6309 / 0.7951 | False | False | 0 | I'm in room C (the living room). |
| c12 | nav | SUCCESS | llm (1 / 0 / 0) | 17.525 / 13.394 / 6.53 | 0.3726 / 0.4875 | False | False | 0 | I'm at the toolbox in room D (the kitchen). |
| c13 | nav | FAIL | llm (1 / 0 / 0) | 32.917 / 22.244 / 9.13 | 0.0 / 0.0 | True | False | 1 | repaired: the plan's final 'pass' became 'stop' near the same landmark I'm at the blue box in room B (the office). On the way I went past th |
| c14 | nav | SUCCESS | keyword (1 / 0 / 1) | 19.271 / 15.217 / 6.97 | 0.3617 / 0.458 | False | False | 0 | I'm between the mannequin in room D (the kitchen) and the chair in room D (the kitchen). |
| c15 | refusal | OK (got UNKNOWN_ROOM, expected UNKNOWN_ROOM, moved 0.0 m) | - (0 / 0 / 0) | | | | | | There is no room G. I know rooms A, B, C and D. |
| c16 | refusal | OK (got UNKNOWN_LANDMARK, expected UNKNOWN_LANDMARK, moved 0.0 m) | prefilter (0 / 0 / 0) | | | | | | I don't know a place or landmark called the bookshelf, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), r |
| c17 | refusal | OK (got LANDMARK_NOT_FOUND, expected LANDMARK_NOT_FOUND, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I haven't seen the yellow barrel yet, so I can't use it as a landmark. Shall I explore first? |
| c18 | refusal | OK (got LANDMARK_NOT_FOUND, expected LANDMARK_NOT_FOUND, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I haven't seen the toolbox in room C yet, so I can't use it as a landmark. Shall I explore first? |
| c19 | refusal | OK (got AMBIGUOUS, expected AMBIGUOUS, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I know more than one traffic cone: the traffic cone in room A (the hallway) or the traffic cone in room D (the kitchen). Which one? |
| c20 | refusal | OK (got AMBIGUOUS, expected AMBIGUOUS, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I know more than one box: the red box in room A (the hallway) or the blue box in room B (the office) or the yellow box in room C (the living |
| c21 | refusal | OK (got IMPOSSIBLE, expected IMPOSSIBLE, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | You asked me to avoid room B (the office), but the blue box in room B (the office) is in room B (the office). |
| c22 | refusal | OK (got IMPOSSIBLE, expected IMPOSSIBLE, moved 0.0 m) | llm (1 / 0 / 0) | | | | | | I can't reach room D (the kitchen) without going through room B (the office) or room C (the living room). |

Model answers that were not used (rejected by the validator / failed call; the keyword fallback ran instead):

| episode | kind | error | notes | model output |
|---|---|---|---|---|
| c14 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "mannequin"}}}, {"action": "stop", "target": {"object": {"class": "chair"}}}], "avoid": []}` |
| c17 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "barrel", "color": "yellow"}}}], "avoid": []}` |
| c18 | rejected | DROPPED | object | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room C"}}], "avoid": []}` |
| c19 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "traffic_cone"}}}], "avoid": []}` |
| c20 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "box"}}}], "avoid": []}` |
| c21 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "box", "color": "blue"}}}], "avoid": ["room B"]}` |

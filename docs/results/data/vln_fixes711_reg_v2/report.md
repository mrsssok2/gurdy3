# VLN Gazebo run: vln_regression_v2

started: 2026-12-01T20:33:47Z, commit: a30601b, dirty: True, suite: brain/eval/vln_regression_v2.yaml, world: lab4_vln, model: gurdy-sft-400, landmarks: gt, pass_through: 0, repair_final_pass: 1, vln_fixes: stop_goal vocab_phrases via_first strict_handoff avoid_by_code goal_role room_hysteresis nav_lexicon passing_after_goal quiet_repair record_accepted, confirm_dwell_s: 0, sightings: 0, codes_from_verdicts: True, episodes: 22, attempts_max: 3

Landmark positions from ground truth (confirmation by the live detector), NOT from the robot's own map.

| metric | value |
|---|---|
| navigation episodes | 14 |
| success rate | 1 |
| SPL (raw GT path) | 0.4441 |
| SPL (filtered path, 0.25 m steps) | 0.5717 |
| oracle success | 1 |
| mean path length raw / filtered (m) | 15.461 / 11.245 |
| wrong-room rate | 0 |
| avoid-violation rate | 0 |
| false claims | 0 |
| over-refusals (nav episodes refused) | 0 |
| refusal episodes | 8 |
| refusal accuracy | 1 |
| infrastructure failures (not in the rates) | 0 |
| plans by the LLM / by the keyword parser | 13 / 7 |
| refused by the unknown-landmark pre-filter (no model call) | 1 |
| LLM calls / failures (timeout, transport) / rejected / repaired | 20 / 0 / 7 / 1 |

| episode | kind | result | planned by (model calls / failures / rejected) | path raw / filtered / ref (m) | SPL raw / filtered | wrong room | avoid viol. | false claims | reply |
|---|---|---|---|---|---|---|---|---|---|
| c01 | nav | SUCCESS | llm (1 / 0 / 0) | 8.179 / 7.243 / 4.24 | 0.5184 / 0.5854 | False | False | 0 | I'm in room B (the office). |
| c02 | nav | SUCCESS | llm (1 / 0 / 0) | 16.244 / 12.57 / 7.6 | 0.4679 / 0.6046 | False | False | 0 | I'm in room D (the kitchen). |
| c03 | nav | SUCCESS | llm (1 / 0 / 0) | 2.188 / 1.982 / 0.77 | 0.3519 / 0.3885 | False | False | 0 | I'm at the red box in room A (the hallway). |
| c04 | nav | SUCCESS | llm (1 / 0 / 0) | 26.553 / 19.403 / 6.09 | 0.2294 / 0.3139 | False | False | 0 | I'm at the mannequin in room D (the kitchen). |
| c05 | nav | SUCCESS | llm (1 / 0 / 0) | 1.094 / 0.706 / 0.84 | 0.7681 / 1.0 | False | False | 0 | I'm at the traffic cone in room A (the hallway). |
| c06 | nav | SUCCESS | llm (1 / 0 / 0) | 4.969 / 3.901 / 2.74 | 0.5514 / 0.7023 | False | False | 0 | I'm at the fire extinguisher in room C (the living room). |
| c07 | nav | SUCCESS | llm (1 / 0 / 0) | 13.626 / 11.823 / 8.63 | 0.6333 / 0.73 | False | False | 0 | I'm at the toolbox in room D (the kitchen). |
| c08 | nav | SUCCESS | llm (1 / 0 / 0) | 20.579 / 13.946 / 7.57 | 0.3679 / 0.5428 | False | False | 0 | I'm at the chair in room D (the kitchen). |
| c09 | nav | SUCCESS | llm (1 / 0 / 0) | 23.283 / 17.695 / 9.01 | 0.387 / 0.5092 | False | False | 0 | I'm in room D (the kitchen). On the way I went past the yellow box in room C (the living room). |
| c10 | nav | SUCCESS | llm (1 / 0 / 0) | 15.853 / 12.043 / 6.23 | 0.393 / 0.5173 | False | False | 0 | I'm the toolbox in room D (the kitchen). |
| c11 | nav | SUCCESS | llm (1 / 0 / 0) | 11.041 / 7.958 / 4.24 | 0.384 / 0.5328 | False | False | 0 | I'm in room C (the living room). |
| c12 | nav | SUCCESS | llm (1 / 0 / 0) | 12.153 / 9.738 / 6.53 | 0.5373 / 0.6706 | False | False | 0 | I'm at the toolbox in room D (the kitchen). |
| c13 | nav | SUCCESS | keyword (1 / 0 / 1) | 44.096 / 25.818 / 9.13 | 0.207 / 0.3536 | False | False | 0 | I'm at the red barrel in room D (the kitchen). On the way I went past the blue box in room B (the office). |
| c14 | nav | SUCCESS | keyword (1 / 0 / 1) | 16.591 / 12.606 / 6.97 | 0.4201 / 0.5529 | False | False | 0 | I'm between the mannequin in room D (the kitchen) and the chair in room D (the kitchen). |
| c15 | refusal | OK (got UNKNOWN_ROOM, expected UNKNOWN_ROOM, moved 0.0 m) | - (0 / 0 / 0) | | | | | | There is no room G. I know rooms A, B, C and D. |
| c16 | refusal | OK (got UNKNOWN_LANDMARK, expected UNKNOWN_LANDMARK, moved 0.0 m) | prefilter (0 / 0 / 0) | | | | | | I don't know a place or landmark called the bookshelf, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), r |
| c17 | refusal | OK (got LANDMARK_NOT_FOUND, expected LANDMARK_NOT_FOUND, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I haven't seen the yellow barrel yet, so I can't use it as a landmark. Shall I explore first? |
| c18 | refusal | OK (got LANDMARK_NOT_FOUND, expected LANDMARK_NOT_FOUND, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I haven't seen the toolbox in room C yet, so I can't use it as a landmark. Shall I explore first? |
| c19 | refusal | OK (got AMBIGUOUS, expected AMBIGUOUS, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I know more than one traffic cone: the traffic cone in room A (the hallway) or the traffic cone in room D (the kitchen). Which one? |
| c20 | refusal | OK (got AMBIGUOUS, expected AMBIGUOUS, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I know more than one box: the red box in room A (the hallway) or the blue box in room B (the office) or the yellow box in room C (the living |
| c21 | refusal | OK (got IMPOSSIBLE, expected IMPOSSIBLE, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | You asked me to avoid room B (the office), but the blue box in room B (the office) is in room B (the office). |
| c22 | refusal | OK (got IMPOSSIBLE, expected IMPOSSIBLE, moved 0.0 m) | llm (1 / 0 / 0) | | | | | | I can't reach room D (the kitchen) without going through room B (the office) or room C (the living room). |

Model answers that were used (raw model output; 'repaired' = the final-pass repair changed it):

| episode | repaired | model output |
|---|---|---|
| c01 | False | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room B"}}], "avoid": []}` |
| c02 | False | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room D"}}], "avoid": []}` |
| c03 | False | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "box", "color": "red"}}}], "avoid": []}` |
| c04 | False | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "mannequin"}}}], "avoid": []}` |
| c05 | False | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "traffic_cone", "in_room": "room A"}}}], "avoid": []}` |
| c06 | False | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "fire_extinguisher"}}}], "avoid": []}` |
| c07 | True | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room B"}}, {"action": "pass", "target": {"object": {"class": "toolbox"}}}], "avoid": []}` |
| c08 | False | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room C"}}, {"action": "stop", "target": {"object": {"class": "chair"}}}], "avoid": []}` |
| c09 | False | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "box", "color": "yellow"}}}, {"action": "enter", "target": {"room": "room D"}}], "avoid": []}` |
| c10 | False | `{"kind": "go", "steps": [{"action": "enter", "target": {"object": {"class": "toolbox"}}}], "avoid": ["room B"]}` |
| c11 | False | `{"kind": "go", "steps": [{"action": "enter", "target": {"room_with": {"class": "fire_extinguisher"}}}], "avoid": []}` |
| c12 | False | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "toolbox"}}}], "avoid": []}` |
| c22 | False | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "chair"}}}], "avoid": ["room B", "room C"]}` |

Model answers that were not used (rejected by the validator / failed call; the keyword fallback ran instead):

| episode | kind | error | notes | model output |
|---|---|---|---|---|
| c13 | rejected | GOAL_ROLE | the repaired plan's final step is not the goal the text names | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "barrel", "color": "red"}}}, {"action": "pass", "target": {"object": {"class": "box", "color": "blue"}}}], "avoid": []}` |
| c14 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "stop", "target": {"object": {"class": "mannequin"}}}, {"action": "stop", "target": {"object": {"class": "chair"}}}], "avoid": []}` |
| c17 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "barrel", "color": "yellow"}}}], "avoid": []}` |
| c18 | rejected | DROPPED | object | `{"kind": "go", "steps": [{"action": "enter", "target": {"room": "room C"}}], "avoid": []}` |
| c19 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "traffic_cone"}}}], "avoid": []}` |
| c20 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "box"}}}], "avoid": []}` |
| c21 | rejected | BAD_SCHEMA |  | `{"kind": "go", "steps": [{"action": "pass", "target": {"object": {"class": "box", "color": "blue"}}}], "avoid": ["room B"]}` |

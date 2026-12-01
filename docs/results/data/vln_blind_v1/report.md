# VLN Gazebo run: vln_blind_v1

started: 2026-12-01T06:46:05Z, commit: ced5f8c, dirty: True, suite: brain/eval/blind/vln_blind_v1.yaml, world: lab4_vln, model: gurdy-sft-400, landmarks: gt, pass_through: 0, repair_final_pass: 1, episodes: 22, attempts_max: 3

Landmark positions from ground truth (confirmation by the live detector), NOT from the robot's own map.

| metric | value |
|---|---|
| navigation episodes | 14 |
| success rate | 0.7143 |
| SPL (raw GT path) | 0.2897 |
| SPL (filtered path, 0.25 m steps) | 0.3764 |
| oracle success | 0.7857 |
| mean path length raw / filtered (m) | 14.296 / 10.684 |
| wrong-room rate | 0.2143 |
| avoid-violation rate | 0 |
| false claims | 0 |
| over-refusals (nav episodes refused) | 2 |
| refusal episodes | 8 |
| refusal accuracy | 0.5 |
| infrastructure failures (not in the rates) | 0 |
| plans by the LLM / by the keyword parser | 7 / 8 |
| refused by the unknown-landmark pre-filter (no model call) | 3 |
| LLM calls / failures (timeout, transport) / rejected / repaired | 16 / 0 / 9 / 1 |

| episode | kind | result | planned by (model calls / failures / rejected) | path raw / filtered / ref (m) | SPL raw / filtered | wrong room | avoid viol. | false claims | reply |
|---|---|---|---|---|---|---|---|---|---|
| b01 | nav | SUCCESS | llm (1 / 0 / 0) | 28.385 / 21.937 / 4.24 | 0.1494 / 0.1933 | False | False | 0 | I'm in room C (the living room). |
| b02 | nav | SUCCESS | llm (1 / 0 / 0) | 18.911 / 14.024 / 7.6 | 0.4019 / 0.5419 | False | False | 0 | I'm in room D (the kitchen). |
| b03 | nav | FAIL | - (0 / 0 / 0) | 0.006 / 0.004 / 4.59 | 0.0 / 0.0 | True | False | 0 | Stopped. |
| b04 | nav | REFUSED UNKNOWN_LANDMARK | prefilter (0 / 0 / 0) | 0.0 / 0.0 / 2.74 | 0.0 / 0.0 | True | False | 0 | I don't know a place or landmark called the fire, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), room C |
| b05 | nav | SUCCESS | llm (1 / 0 / 0) | 13.938 / 9.834 / 6.23 | 0.447 / 0.6335 | False | False | 0 | I'm at the toolbox in room D (the kitchen). |
| b06 | nav | SUCCESS | llm (1 / 0 / 0) | 6.213 / 5.529 / 4.18 | 0.6728 / 0.756 | False | False | 0 | repaired: the plan's final 'pass' became 'stop' near the same landmark I'm at the yellow box in room C (the living room). |
| b07 | nav | SUCCESS | llm (1 / 0 / 0) | 15.62 / 12.42 / 7.6 | 0.4866 / 0.6119 | False | False | 0 | I'm in room D (the kitchen). |
| b08 | nav | SUCCESS | llm (1 / 0 / 0) | 20.276 / 16.407 / 7.49 | 0.3694 / 0.4565 | False | False | 0 | I'm at the traffic cone in room D (the kitchen). On the way I went past the blue box in room B (the office). |
| b09 | nav | FAIL | llm (1 / 0 / 0) | 16.747 / 13.664 / 8.54 | 0.0 / 0.0 | False | False | 0 | I'm in room D (the kitchen), but I couldn't see the chair in room D (the kitchen) where I remembered it, so I can't say I'm there. |
| b10 | nav | REFUSED DROPPED | - (1 / 0 / 1) | 0.171 / 0.16 / 8.25 | 0.0 / 0.0 | True | False | 0 | Going to room C, 4.4 metres. |
| b11 | nav | SUCCESS | keyword (1 / 0 / 1) | 20.932 / 14.963 / 7.6 | 0.3631 / 0.5079 | False | False | 0 | I'm in room D (the kitchen). |
| b12 | nav | SUCCESS | keyword (1 / 0 / 1) | 31.509 / 18.893 / 7.67 | 0.2434 / 0.406 | False | False | 0 | I'm at the red barrel in room D (the kitchen). |
| b13 | nav | SUCCESS | keyword (1 / 0 / 1) | 7.604 / 6.04 / 4.18 | 0.5497 / 0.692 | False | False | 0 | I'm at the yellow box in room C (the living room). |
| b14 | nav | SUCCESS | keyword (1 / 0 / 1) | 19.835 / 15.705 / 7.4 | 0.3731 / 0.4712 | False | False | 0 | I'm between the toolbox in room D (the kitchen) and the chair in room D (the kitchen). |
| b15 | refusal | OK (got NO_FREE_SPOT, expected NO_FREE_SPOT, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | There is no free spot left of the blue barrel in room B (the office) where I fit. |
| b16 | refusal | WRONG (got None, expected UNKNOWN_ROOM, moved 0.0 m) | - (0 / 0 / 0) | | | | | | There is no room F. I know rooms A, B, C and D. |
| b17 | refusal | OK (got UNKNOWN_LANDMARK, expected UNKNOWN_LANDMARK, moved 0.0 m) | prefilter (0 / 0 / 0) | | | | | | I don't know a place or landmark called the sofa, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), room C |
| b18 | refusal | OK (got LANDMARK_NOT_FOUND, expected LANDMARK_NOT_FOUND, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I haven't seen the green box yet, so I can't use it as a landmark. Shall I explore first? |
| b19 | refusal | WRONG (got None, expected AMBIGUOUS, moved 0.004 m) | - (0 / 0 / 0) | | | | | | Stopped. |
| b20 | refusal | OK (got IMPOSSIBLE, expected IMPOSSIBLE, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | You asked me to avoid room C (the living room), but room C (the living room) is in room C (the living room). |
| b21 | refusal | WRONG (got IMPOSSIBLE, expected UNREACHABLE, moved 0.0 m) | keyword (1 / 0 / 1) | | | | | | I can't reach room D (the kitchen) without going through room B (the office) or room C (the living room). |
| b22 | refusal | WRONG (got UNKNOWN_LANDMARK, expected LANDMARK_NOT_FOUND, moved 0.0 m) | prefilter (0 / 0 / 0) | | | | | | I don't know a place or landmark called the fire, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), room C |

Model answers that were not used (rejected by the validator / failed call; the keyword fallback ran instead):

| episode | kind | error | notes | model output |
|---|---|---|---|---|
| b10 | rejected | DROPPED | room | `{"kind":"go","steps":[{"action":"enter","target":{"room":"room D"}}]}` |
| b11 | rejected | AVOID_DROPPED | room B | `{"kind":"go","steps":[{"action":"enter","target":{"room":"room D"}},{"action":"stop","target":{"room":"room B"}}]}` |
| b12 | rejected | AVOID_DROPPED | room C | `{"kind":"go","steps":[{"action":"pass","target":{"object":{"class":"barrel","color":"red"}}},{"action":"stop","target":{"room":"room C"}}]}` |
| b13 | rejected | BAD_SCHEMA |  | `{"kind":"go","steps":[{"action":"pass","target":{"object":{"class":"box","color":"yellow"}}},{"action":"stop","target":{"object":{"class":"box","color":"yellow"}}},{"action":"stop","target":{"object":{"class":"box","color":"yellow"}}},{"action":"stop","target":{"object":{"class":"box","color":"yellow"}}},{"action":"stop","target":{"object":{"class":"box","color":"yellow"}}},{"action":"stop","targe` |
| b14 | rejected | BAD_SCHEMA |  | `{"kind":"go","steps":[{"action":"stop","target":{"object":{"class":"toolbox","color":"green"}}},{"action":"stop","target":{"object":{"class":"chair"}}}]}` |
| b15 | rejected | UNSAID | room room A | `{"kind":"go","steps":[{"action":"stop","target":{"object":{"class":"barrel","color":"blue","in_room":"room A"}}}]}` |
| b18 | rejected | BAD_SCHEMA |  | `{"kind":"go","steps":[{"action":"pass","target":{"object":{"class":"box","color":"green"}}}]}` |
| b20 | rejected | AVOID_DROPPED | room C | `{"kind":"go","steps":[{"action":"stop","target":{"room":"room C"}}]}` |
| b21 | rejected | BAD_SCHEMA |  | `{"kind":"go","steps":[{"action":"enter","target":{"room":"room D"}},{"action":"stop","target":{"room":"room B"}},{"action":"stop","target":{"room":"room C"}}]}` |

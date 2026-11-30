# VLN Gazebo run: vln_episodes_dev

started: 2026-11-30T12:59:12Z, commit: 9fd64e9, dirty: True, suite: brain/eval/vln_episodes_dev.yaml, world: lab4_vln, model: gurdy-sft-400, landmarks: gt, pass_through: 0, repair_final_pass: 1, episodes: 3, attempts_max: 3

| metric | value |
|---|---|
| navigation episodes | 2 |
| success rate | 1 |
| SPL (raw GT path) | 0.4495 |
| SPL (filtered path, 0.25 m steps) | 0.5468 |
| oracle success | 1 |
| mean path length raw / filtered (m) | 17.454 / 14.31 |
| wrong-room rate | 0 |
| avoid-violation rate | 0 |
| false claims | 0 |
| over-refusals (nav episodes refused) | 0 |
| refusal episodes | 1 |
| refusal accuracy | 1 |
| infrastructure failures (not in the rates) | 0 |
| plans by the LLM / by the keyword parser | 1 / 2 |
| LLM calls / failures (timeout, transport) / rejected / repaired | 2 / 0 / 1 / 0 |

| episode | kind | result | planned by (model calls / failures / rejected) | path raw / filtered / ref (m) | SPL raw / filtered | wrong room | avoid viol. | false claims | reply |
|---|---|---|---|---|---|---|---|---|---|
| dev_kitchen_chair_barrel | nav | SUCCESS | llm (1 / 0 / 0) | 18.87 / 15.158 / 8.02 | 0.425 / 0.5291 | False | False | 0 | I'm at the red barrel in room D (the kitchen). On the way I went past the chair in room D (the kitchen). |
| dev_kitchen_avoid_office | nav | SUCCESS | keyword (1 / 0 / 1) | 16.038 / 13.463 / 7.6 | 0.4739 / 0.5645 | False | False | 0 | I'm in room D (the kitchen). |
| dev_unknown_sofa | refusal | OK (got UNKNOWN_LANDMARK, expected UNKNOWN_LANDMARK, moved 0.0 m) | keyword (0 / 0 / 0) | | | | | | I don't know a place or landmark called the sofa, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), room C |

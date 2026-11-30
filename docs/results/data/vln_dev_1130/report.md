# VLN Gazebo run: vln_episodes_dev

started: 2026-11-30T12:02:20Z, commit: 13ae2e9, dirty: True, suite: brain/eval/vln_episodes_dev.yaml, world: lab4_vln, model: gurdy-sft-400, landmarks: gt, pass_through: 0, repair_final_pass: 1, episodes: 3, attempts_max: 3

| metric | value |
|---|---|
| navigation episodes | 2 |
| success rate | 1 |
| SPL (raw GT path) | 0.4661 |
| SPL (filtered path, 0.25 m steps) | 0.6305 |
| oracle success | 1 |
| mean path length raw / filtered (m) | 17.543 / 12.774 |
| wrong-room rate | 0 |
| avoid-violation rate | 0 |
| false claims | 0 |
| over-refusals (nav episodes refused) | 0 |
| refusal episodes | 1 |
| refusal accuracy | 1 |
| infrastructure failures (not in the rates) | 0 |

| episode | kind | result | path raw / filtered / ref (m) | SPL raw / filtered | wrong room | avoid viol. | false claims | reply |
|---|---|---|---|---|---|---|---|---|
| dev_kitchen_chair_barrel | nav | SUCCESS | 14.046 / 10.708 / 8.02 | 0.571 / 0.7489 | False | False | 0 | I'm at the red barrel in room D (the kitchen). On the way I went past the chair in room D (the kitchen). |
| dev_kitchen_avoid_office | nav | SUCCESS | 21.039 / 14.84 / 7.6 | 0.3612 / 0.5121 | False | False | 0 | I'm in room D (the kitchen). |
| dev_unknown_sofa | refusal | OK (got UNKNOWN_LANDMARK, expected UNKNOWN_LANDMARK, moved 0.0 m) | | | | | | I don't know a place or landmark called the sofa, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), room C |

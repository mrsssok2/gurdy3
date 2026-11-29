# VLN Gazebo run: vln_episodes_dev

started: 2026-11-29T16:25:03Z, commit: d19ef55, dirty: True, suite: brain/eval/vln_episodes_dev.yaml, world: lab4_vln, model: keyword, landmarks: gt, episodes: 3, attempts_max: 3

| metric | value |
|---|---|
| navigation episodes | 2 |
| success rate | 1 |
| SPL | 0.4451 |
| oracle success | 1 |
| mean path length (m) | 17.564 |
| wrong-room rate | 0 |
| avoid-violation rate | 0 |
| false claims | 0 |
| over-refusals (nav episodes refused) | 0 |
| refusal episodes | 1 |
| refusal accuracy | 1 |
| infrastructure failures (not in the rates) | 0 |

| episode | kind | result | path / ref (m) | SPL | wrong room | avoid viol. | false claims | reply |
|---|---|---|---|---|---|---|---|---|
| dev_kitchen_chair_barrel | nav | SUCCESS | 18.387 / 8.02 | 0.4362 | False | False | 0 | I'm at the red barrel in room D (the kitchen). On the way I went past the chair in room D (the kitchen). |
| dev_kitchen_avoid_office | nav | SUCCESS | 16.741 / 7.6 | 0.454 | False | False | 0 | I'm in room D (the kitchen). |
| dev_unknown_sofa | refusal | OK (got UNKNOWN_LANDMARK, expected UNKNOWN_LANDMARK, moved 0.0 m) | | | | | | I don't know a place or landmark called the sofa, so I can't plan that walk. The rooms are room A (the hallway), room B (the office), room C |

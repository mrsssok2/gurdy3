# Overnight 2026-11-29: fetch retest + first VLN Gazebo dev run + VLM GPU eval

Output `docs/results/data/overnight_1129_vln`. No training in this run. Fetch success = Gazebo ground truth. VLN = 3 DEV episodes (never a held-out result).

## Blocks

| block | runs | last rc | wall (min, all runs) | outcome |
|---|---|---|---|---|
| fetch | 0 | - | - | not run (SKIP_FETCH=1 or the run ended before it) |
| vln | 1 | 0 | 21 | ran |
| vlm | 0 | - | - | not run (SKIP_VLM=1 or the run ended before it) |

Ollama after the final unload: no model loaded.

## a) Fetch retest: mini_toolbox_1/2/3 + mini_cone_1/2/3 (GT pose track on)

No fetch results.

## b) VLN Gazebo dev run (3 DEV episodes, keyword planner, graded from GT)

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

## c) VLM GPU eval (describe_view candidates)

No VLM results.

## System monitor (10 s, fsync'd)

118 samples 2026-11-29T16:25:03Z .. 2026-11-29T16:45:59Z: WSL available min 2963 MB, swap max 1081 MB, Windows free min 292 MB, GPU temperature max 58.9 C, power max 19.18 W, VRAM max 905.0 MB, AC offline samples 0, collector errors 0.


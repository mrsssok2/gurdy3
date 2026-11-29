# Overnight 2026-11-29: fetch retest + first VLN Gazebo dev run + VLM GPU eval

Output `docs/results/data/overnight_1129_bc`. No training in this run. Fetch success = Gazebo ground truth. VLN = 3 DEV episodes (never a held-out result).

## Blocks

| block | runs | last rc | wall (min, all runs) | outcome |
|---|---|---|---|---|
| fetch | 0 | - | - | not run (SKIP_FETCH=1 or the run ended before it) |
| vln | 3 | 1 | 0 | SKIPPED: 3 failed starts |
| vlm | 1 | 0 | 30 | ran |

Ollama after the final unload: no model loaded.

## a) Fetch retest: mini_toolbox_1/2/3 + mini_cone_1/2/3 (GT pose track on)

No fetch results.

## b) VLN Gazebo dev run (3 DEV episodes, keyword planner, graded from GT)

No VLN results.

## c) VLM GPU eval (describe_view candidates)

# VLM eval

60 frames from /home/mahadev/projects/gurdy3/datasets/cone_check_normals, /home/mahadev/projects/gurdy3/datasets/synth_v31_body (seed 0)

| model | JSON ok | precision | hallucination | recall | colour acc. | latency p50 / p95 s | VRAM peak MiB | tool false statements (GT / corrupted) | invariant violations |
|---|---|---|---|---|---|---|---|---|---|
| moondream | 0.5833 | 0.4333 | 0.5667 | 0.1688 | 0.5385 | 1.906 / 5.057 | 3013 | 0 / 21 | 0 |
| qwen2.5vl:3b | 0.8833 | 0.5882 | 0.4118 | 0.155 | 0.2632 | 1.082 / 4.595 | 4906 | 0 / 23 | 0 |

## System monitor (10 s, fsync'd)

184 samples 2026-11-29T15:42:24Z .. 2026-11-29T16:14:44Z: WSL available min 328 MB, swap max 6503 MB, Windows free min 105 MB, GPU temperature max 82.5 C, power max 70.31 W, VRAM max 4911.0 MB, AC offline samples 0, collector errors 0.


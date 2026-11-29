# Overnight 2026-11-29 plan (`scripts/overnight_1129.sh`, prepared, NOT run; the user launches it ~22:30 IST = 17:00 UTC)

One batch under the shared GPU lock, the system monitor (`scripts/sys_monitor.py`, 10 s) for the whole night, **no training**.
Launch: `nohup scripts/overnight_1129.sh > /tmp/overnight_1129.out 2>&1 &` (`VLM_PULL=1` also downloads the VLM models, see c).
Morning summary: `docs/results/overnight_1129.md`; results `docs/results/data/overnight_1129/`; committed + pushed at the end.
If another project holds the GPU lock at launch, the batch waits for it (the 10 h limit starts when the script starts).

| block | what | typical | worst = hard budget | basis |
|---|---|---|---|---|
| a) fetch | mini_toolbox_1/2/3 + mini_cone_1/2/3, today's fixes, GT pose track on (`overnight_1128.sh ONLY=... SKIP_CONE=1`) | ~100 min | 200 min | MEASURED: these placements took 4.2-32.4 min per try incl. stack start / stop (median 17.1, mean 16.4, n 15, 2026-11-28/29); worst 6 x (30 min try limit + 3) |
| b) VLN | `scripts/vln_dev_run.sh`: 3 DEV episodes (limits 1200 / 1200 / 300 s sim), keyword planner, GT grading, `WALL_FACTOR=3` | ~60 min | 150 min | NOT measured (first run): ~0.4 x real time -> up to ~2700 s wall for the sim limits of all three + 3 stack starts; the script itself says 25-60 min |
| c) VLM | `scripts/vlm_eval.sh` moondream + qwen2.5vl:3b on 60 rendered frames; every Ollama model unloaded at the end (checked via /api/ps) | ~20 min | 90 min | NOT measured: 120 VLM calls + 2 model loads; **+ the download with VLM_PULL=1** |
| total | | **~3 h** | ~7.5 h (+ 10 min summary / commit) | |

Rules: a block that fails to START (non-zero exit without results) is retried after 60 s and skipped after 3 failed starts in a row
(block a also keeps overnight_1128's own rule: 3 failed stack starts in a row skip the rest); a block is not started when even its
typical time no longer fits before the deadline, and runs with what is left when its worst case does not; every block runs under
`timeout` (its own clean-up runs; the VLN container `gurdy3_vln_eval` is removed afterwards).

**Before launch (user decision):** the VLM models are NOT installed in this Ollama (`~/ollama_models` has only qwen3 0.6b / 1.7b).
Without `VLM_PULL=1` block c skips both models (logged) and does nothing. With it, ~1.7 + ~3 GB are downloaded during the night;
earlier downloads on this connection ran at ~100 kB/s, which would take hours -> better pull them beforehand
(`OLLAMA_MODELS=~/ollama_models ~/ollama/bin/ollama pull moondream` and `... qwen2.5vl:3b` with the project's Ollama running).

What the morning summary answers: (a) do toolboxes still fall with the split re-approach (GT pose track: first disturbance + phase,
per try) and do the cones match ('orange' with >= 2 votes); (b) the first VLN success / route / avoid numbers on the 3 DEV episodes
(dev, never held-out); (c) hallucination / recall per VLM model; plus the monitor extremes (RAM, Windows free memory, GPU, AC).

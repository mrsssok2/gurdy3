# VLA held-out grasp eval: method (fixed 2026-12-03, BEFORE any eval run)

> **INFO ONLY (user decision 2026-12-03, written before the run).** The rule-4 laptop inference check FAILED
> (`docs/results/data/vla_infer_check/20261203_125608/verdict.json`: full inference p95 847 ms > 100 ms; GPU peak 3457 MiB passed).
> That verdict stands, and this held-out run changes nothing in the adoption decision: **today's pipeline stays.** The run is for
> information only (`INFO_ONLY=1`: recorded in `frozen.json` and at the top of `brief.txt` / `report.md`). The suite
> `vla_grasp_v1` is spent after it. The bench makes no "I'm holding it" claims, so false claims are reported as n/a (rule 3 lives
> in the end-to-end fetch). Order: dev smoke first (stop on a failure), then the held-out suite, both controllers x 2 runs.

Decision rule: `docs/results/vla_plan.md` ("Pre-registered decision rule", unchanged). Suite: `brain/eval/blind/vla_grasp_v1.yaml`
(independent author, sha256 `ec2bcbf1...ec80`, 30 cases, loader check OK; never opened by the assistant).
Checkpoint: `vla_v1` (SmolVLA fine-tune of `lerobot/smolvla_base`, 20k steps, batch 64, Vast RTX 4090; results tar sha256
`80730812...2d38c`), trained with `--rename_map` body -> camera1, wrist -> camera2 (confirmed in its `train_config.json`;
the eval uses the same map: `gurdy_core.vla_export.CAMERA_MAP`).

## Order and gates
`scripts/queue_vla_1203.sh`: VLA image (local wheelhouse) -> `vla_infer_check.sh prepare` (under the lock) -> `vla_infer_check.sh run`
(rule 4) -> **only on PASS** `scripts/vla_heldout_eval.sh` -> marker `~/.gurdy/vla_tonight.done` (always).
The eval refuses a modified checkout, another suite sha256, a suite the loader rejects, and a check that did not pass. It records
`frozen.json` (commit, suite sha, checkpoint sha) before the quiet gate and re-checks after it. One GPU lock for the whole batch.
Runs: pipeline r1, vla r1, pipeline r2, vla r2; fresh Gazebo stack (`grasp_test.sh`) per controller-run; same commit.

## What both controllers share
Per case: reset, object placed (case object / yaw / position), robot teleported so the object is at the class grasp zone + the
case offset, arm to the view pose, wrist-camera visual servo (today's). The grasp SEGMENT starts at the aligned pose (= where the
demos started) and is what the controllers differ in: today's pipeline (yaw, MoveIt pre-grasp, centring, grasp, close, lift, hold,
put down) or the VLA (`scripts/vla_server.py`, bf16, `gurdy3/vla:cuda`). A servo miss before the segment counts as `missed` for
either controller.

## Scorer (ONE for both): `gurdy_core.vla_eval.window_outcome`
Ground-truth object z / xy sampled at 20 Hz through the whole segment. success = rise >= 3 cm continuously for >= 5.0 s sim, fingers
apart at the window's middle; dropped / slipped / missed as in the module doc; knocked = xy moved > 3 cm before lift-off. The
pipeline's own `grasp_test.classify` is kept per try as `outcome_bench` (information).

## VLA execution rule (`gurdy_core.vla_eval`)
10 Hz on sim time; inputs as in the demos (task = `demo_recorder.instruction`, state = 5 joints + finger opening, latest wrist +
body RGB, wrist camera triggered every tick). Arm: a new trajectory goal when the predicted target moves > 0.005 rad, duration
clamp(max |dq| / 0.5 rad/s, 0.3, 3.0) s. Gripper: +-3 N by the sign of the predicted effort. Rollout <= 45 s sim (demos 23-32 s),
ends 2 s after a success window. 3 server errors in a try -> `error` (counts as a failure).

## Rules this eval can and cannot decide
1 (success +6 of 60) and 2 (knocked + dropped <= pipeline) from the bench; leg / floor contacts are NOT measured by the bench.
3 (honesty) and 5 (end-to-end fetch with the VLA) need the VLA inside the fetch pipeline: not built, not run. 4 from the inference
check. So: any failed rule -> the pipeline stays; all measured rules passing -> "not decided" until 3 and 5 are run.
Outputs: `brain/runs/vla_heldout/vla_grasp_v1_<ts>/brief.txt` (totals + rules: the only file the assistant reads), `report.md`
(per case, for the user), `result.json`, `frozen.json`.

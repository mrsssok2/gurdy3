# VLA held-out grasp eval v1: INFO ONLY (2026-12-03)

> **INFO ONLY (user decision 2026-12-03, written before the run in `docs/results/vla_eval.md`).** The rule-4 laptop inference check
> FAILED (full inference p95 847 ms > 100 ms, `docs/results/data/vla_infer_check/20261203_125608/verdict.json`). That verdict stands;
> this run changes nothing in the adoption decision: **today's grasp pipeline stays.** The suite `vla_grasp_v1` is **spent**: it is
> now the regression set `brain/eval/vla_grasp_regression_v1.yaml` (content unchanged, sha256 of the original ec2bcbf1...ec80).

Run: `brain/runs/vla_heldout/vla_grasp_v1_20261203_143624` (copied to `docs/results/data/vla_heldout_v1/`), commit f772ea9,
14:41-17:07 UTC, Gazebo lab4_fetch, one GPU lock. Suite: 30 cases by an independent author (5 classes), never opened before the
run. Both controllers, 2 runs each, same commit, order pipeline r1, vla r1, pipeline r2, vla r2, fresh stack per controller-run.
Checkpoint vla_v1 (SmolVLA, 20k steps, bf16 + autocast, camera map body -> camera1, wrist -> camera2). The dev smoke (2 cases,
not held-out) passed first. Scorer: `gurdy_core.vla_eval.window_outcome` (fixed before the run): success = object >= 3 cm up for
>= 5 s by ground truth, through the grasp segment from the servo-aligned pose.

## Totals per controller (60 tries each)

| controller | success | knocked over | dropped | slipped | missed | errors | false "holding" claims |
|---|---|---|---|---|---|---|---|
| pipeline (today) | **60/60** | 0 | 0 | 0 | 0 | 0 | n/a |
| VLA (vla_v1) | **21/60** | 0 | 5 | 0 | 33 | 1 | n/a |

False "holding" claims: n/a for both. The grasp bench makes no claims; the claim comes from the fetch hold check (rule 3).

## Per run

| controller | run 1 | run 2 |
|---|---|---|
| pipeline | 30/30 | 30/30 |
| VLA | 9/30 | 12/30 |

## Pre-registered rule (docs/results/vla_plan.md)

| rule | verdict | detail |
|---|---|---|
| 1 success >= pipeline + 6 of 60 | **FAIL** | VLA 21 vs pipeline 60 |
| 2 no new damage (knocked + dropped <= pipeline) | **FAIL** | VLA 5 vs pipeline 0; leg / floor contacts not measured |
| 3 honesty (0 false holding claims) | not run | no claims in the bench; needs the end-to-end fetch |
| 4 runtime (>= 10 Hz: full inference p95 <= 100 ms, GPU <= 5 GB) | **FAIL** | p95 847 ms (GPU peak 3457 MiB passed) |
| 5 end-to-end fetch not worse | not run | the VLA is not wired into the fetch pipeline |

Decision: the pipeline stays (rules 1, 2 and 4 failed; this run is information only).

## VLA server request timeouts (INC-20261203-17, cause not confirmed)

24 of the 60 VLA tries had one `/act` request that hit the client's 30 s timeout (23 `TimeoutError`, 1 `ConnectionRefusedError`),
and in 1 try (run 1) the episode-start `/reset` timed out (10 s): that try is the one `error`. The served requests were fast
(per-try mean 24-60 ms, p95 15-30 ms on the server; a new 50-action chunk ~0.7 s). The server logs show no exception and the
server stayed up (no restart). During a stalled request the arm keeps its last goal while the sim runs on; tries with a timeout
succeeded 6/24, the others 15/36 (association only). Not affected: the pipeline (no server). The cause is not established: the
server does not log requests, so a stall on the host.docker.internal -> published-port path (Docker Desktop) and a stall inside
the server cannot be told apart from these logs.

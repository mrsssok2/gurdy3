# Needed vs full search scans in Gazebo (2026-12-01): INVALID as a fetch test (detector dead)

Runs `needed_scans_{full,needed}_r{1,2}` (`scripts/queue_needed_scans.sh` r1, `queue_needed_scans_b.sh` r2), lab4_fetch,
mini_toolbox_3 + mini_cone_3, `--search-scan full` vs `--search-scan needed`, 2 rounds each = 8 tries. Reports:
`needed_scans_*_r*.md`, data `data/needed_scans_*`.

## The runs did not test what they were meant to test

**0/8 found, in BOTH modes, because detector_node died at launch in every try** (INC-20261202-01): `det_v32_s.onnx` is gitignored
and was not in this worktree (`chat/launch.log`: "NO_SUCHFILE ... det_v32_s.onnx ... File doesn't exist"). The robot swept all four
rooms blind and answered "I did not find it after N seconds. I looked all around in Room A, Room B, Room D and Room C." Fetch
success and the find outcome are therefore NOT measured. 0 false pick claims.

Fix (main + this branch): `overnight_1128.sh` refuses to start a fetch run when the default detector model is missing in the checkout.
Open, not fixed: the search reports "looked all around" with no detector output (a negative result from missing data).

## What is still measurable: a full blind sweep (no find, no candidate close looks)

"needed" decides scans from camera coverage of the map, not from detections, so a blind sweep still shows the scan part. Search time
from the robot's reply (sim s):

| try | full r1 | full r2 | needed r1 | needed r2 | full mean | needed mean |
|---|---|---|---|---|---|---|
| mini_toolbox_3 | 442 | 428 | 515 | 484 | 435 | 500 (+15 %) |
| mini_cone_3 | 396 | 481 | 378 | 388 | 439 | 383 (-13 %) |
| both | | | | | 437 | 441 (+1 %) |

* No saving shown. The offline replay estimate was about -30 % of a DEV fetch search (`speed_behaviour_1130.md`).
* n = 2 per mode and placement. The spread inside one mode (396 vs 481 s, full, mini_cone_3) is as large as any difference between
  the modes, so no direction can be claimed.
* The blind sweep is not the real case: with a working detector the search stops at a find and adds candidate close looks.
* sim/wall 0.36-0.44 in all tries; no hang, no start failure, no skipped try.

## Next

Re-run the same 8 tries with the detector present (the preflight now guarantees it). Not queued.

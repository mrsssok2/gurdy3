# Faster in behaviour: where mission time goes on DEV, and what to change (2026-11-30)

Branch `speed-behaviour` (NOT merged into main: blind VLN v1 runs from main with its frozen config; nothing here touches it).
All numbers are sim seconds from committed DEV runs (Gazebo ground truth), no new Gazebo run. A DEV Gazebo check comes later,
under the lock.

## 1. VLN legs (6 DEV nav episodes: overnight_1129_vln, vln_dev_1130, vln_dev_1130b)

* **The robot hardly stands still**: 1-4 s per episode with < 0.02 m/s over 3 s. The "stop at every waypoint" itself costs little.
* **Nav2's convergence at each intermediate waypoint** (first within 0.5 m -> arrival at the 0.12 m goal tolerance): 5-6 s per waypoint.
  Where two waypoints are 0.6 m apart ('enter room D' -> 'pass the chair'), the robot loops between them: 27-51 s.
  Total 194 of 1183 s = **16 %**. This is the UPPER bound of what the existing pass-through saves, because pass-through hands over at
  0.5 m (`PASS_THROUGH_M`).
* **Legs are walked 1.2-2.2x their straight length** even after the 0.25 m sway filter (door C -> door D: 3.5 m straight,
  4-7.6 m walked), at 0.03-0.08 m/s along the straight line. This is the biggest loss. Its cause is NOT known: the Nav2 global plan
  length is not logged, so the map path and wandering cannot be told apart.

Proposals:
1. **Pass-through ON** (flag exists: `PASS_THROUGH=1` / `--vln-pass-through`). Expected 5-16 % of VLN episode time on DEV.
   DEV Gazebo check after blind v1 (blind v1 keeps it OFF).
2. **Merge waypoints closer than ~1 m** (an 'enter room' point right before a 'pass' in that room). Expected up to 25 % on episodes
   like dev_kitchen_chair_barrel. This is a VLN planner change, so it waits until after blind v1 (proposal only, no code).
3. **Log the Nav2 global plan length per leg** in the next DEV run, harness side (no agent change), to explain the 1.2-2.2x.

## 2. Fetch search scans: `scan_mode = "needed"` (implemented on this branch, default "full")

Today a full scan at every viewpoint = 4 x (2 s dwell + 90 deg turn at 0.3 rad/s) ~ 29-32 s, also over directions the camera had
already looked at. "needed" (`brain/ros/scan_coverage.py`):
* a room cell counts as looked at after 1.5 s inside the camera cone (hfov 1.047 rad, 2.0 m, free line of sight on the map);
* at a viewpoint: dwell 2 s if unseen cells are in view, then ONE turn (shorter direction) only as far as unseen visible cells need,
  dwell 2 s at the end. Turning at 0.3 rad/s keeps a direction in the cone for 3.5 s, so the turn itself looks.
* no map at the robot -> the full scan;
* the time budget still assumes full scans; rooms are marked scanned as before; the closer look at candidates is unchanged.

Flags: `RosBackend.scan_mode` / `scan_turn_wz` (0.3), `run_text --search-scan needed [--search-scan-wz 0.45]` (fetch harness:
`FETCH_EXTRA="--search-scan needed"`).

Offline DEV estimate (`scripts/scan_replay.py`, `data/speed_behaviour_1130/scan_replay.json`): the coverage model is replayed along
the committed GT tracks of 11 fetch tries (overnight_1129, retest_1129b r1/r2, retest_1130, retest_1130b) on the lab4 map; in-place
periods containing a full scan, search part only (before the first approach):

| | in-place scan time (sim s) | vs measured |
|---|---|---|
| measured | 1927 | |
| needed, 0.3 rad/s | 738 | -62 % |
| needed, 0.45 rad/s | 546 | -72 % |

retest_1130b alone: 197 -> 86 s, about 30 % of its ~370 s search. 15 of 63 scans would be skipped entirely: the room was already
>= 85 % covered within 2 m (mostly repeated room-A viewpoints).

**Caveats:**
* "measured" includes standing before and after each scan.
* The model uses 1 s GT yaw samples, not the detector's sightings.
* Whether small objects are still CONFIRMED (min_hits 8, min_span 2 s) without the intermediate dwells and at 0.45 rad/s
  (2.3 s in the cone) is open. The DEV Gazebo check must show finds unchanged before this is used.
* FakePort tests (`brain/tests/test_scan_needed.py`, 14): the default is unchanged; every room is still scanned; the search is
  faster; "needed" finds whatever "full" finds at 3 placements.

## 3. Approach timing (8 committed tries with phase stamps)

Nav2 approach 12-110 s (distance), turn round **11.0-11.5 s every time** (180 deg at 0.3 rad/s), back-up 2.6-2.8 s, re-approach 0-4 s.

Proposal (no code yet): turn while walking. The Nav2 approach goal could carry the final heading (object behind the robot; omni MPPI
rotates on the way), or turn at 0.45 rad/s. Expected ~7-11 s per fetch, ~2-3 % of a try: worth doing, but after the scans.

## 4. Safety shield

Off in every fetch / VLN stack (`sim.launch.py shield:=false` default; no script sets it). Nothing to gain now. If it is turned on
later: +35 % leg time measured in Phase 8b.

## Expected gain, ranked

1. Search scans "needed": -60..-70 % of scan time, ~-30 % of a fetch search on DEV (estimate; the Gazebo check is pending).
2. VLN pass-through: -5..-16 % of VLN episode time (flag exists; DEV check after blind v1).
3. Waypoint merge (VLN, after blind v1): up to -25 % on close-waypoint episodes.
4. Approach turn while walking: -7..-11 s per fetch.
5. Leg detours 1.2-2.2x: the largest unexplained cost; measure the plan length first.

DEV Gazebo check plan (one batch under the lock, quiet gate):
* mini_cone_3 + mini_toolbox_3 fetch, `--search-scan full` vs `needed`, 2 tries each: search time, find outcome by GT, sightings;
* the 3 VLN DEV episodes with `PASS_THROUGH=1` (after blind v1).

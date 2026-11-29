# Approach for small objects: does the robot walk sideways into them? (2026-11-29; fix APPLIED the same day, see the end)

Context: the mini toolbox was knocked over before the wrist alignment in 2 of 5 toolbox approaches (INC-20261129-04: overnight_1128
mini_toolbox_2, retest_1129 mini_toolbox_3; GT z after = 0.025 m = lying on its side).

## What the approach does (brain/ros/fetch_robot.py `approach`)

1. Nav2 to a stand-off ~0.5 m from the object, facing it (12 cm goal tolerance).
2. Turn 180 degrees in place (measured body drift 10-17 cm on 2026-11-28).
3. Back up 0.25 m straight (the object is now BEHIND the robot, in the arm's grasp zone).
4. **Re-approach** (`_re_approach`, since 2026-11-28): if the object (map pose) is more than 8 cm from the class grasp zone,
   walk straight at it, **diagonally, forward / sideways in one body move**, with the object 0.3-0.6 m behind the robot. Up to 2 moves.

## Evidence (all committed approach records; `python3 scripts/approach_lateral_report.py`)

Yes: 15 of 19 approaches made a re-approach after the back-up, with sideways moves up to 0.22 m.

Rear feet (robot.yaml nominal stance): x -0.229 m, y +-0.169 m from the body centre. The class grasp zone puts a toolbox / cube at
x ~-0.28 m, i.e. **only ~5 cm behind the rear-foot line, between the two rear feet**; cans / cones / extinguishers sit at x ~-0.35 m,
~13 cm behind it. A sideways body move of d brings a rear foot to y = 0.169 - d of the object's line.

| try | class | object x after back-up (m) | sideways re-approach (m) | object x - rear foot x (m) | rear foot y at the end of the sideways move (m) | fell over (GT) |
|---|---|---|---|---|---|---|
| overnight_1128/fetch/can_3 | can | -0.349 | 0.126 | 0.12 | 0.043 | no |
| demo_bring_1128_gui4 | can | -0.364 | 0.119 | 0.135 | 0.05 | no |
| overnight_1128/fetch/can_2 | can | -0.345 | 0.118 | 0.116 | 0.051 | no |
| demo_bring_1128_t1 | can | -0.357 | 0.061 | 0.128 | 0.108 | no |
| overnight_1128/fetch/can_1 | can | -0.356 | 0.0 | 0.127 | 0.169 | no |
| retest_1129/fetch/mini_cone_1 | mini_cone | -0.358 | 0.074 | 0.129 | 0.095 | no |
| overnight_1128/fetch/mini_cone_2 | mini_cone | -0.358 | 0.05 | 0.129 | 0.119 | no |
| overnight_1128/fetch/mini_extinguisher_3 | mini_extinguisher | -0.358 | 0.218 | 0.129 | 0.0 | no |
| overnight_1128/fetch/mini_extinguisher_2 | mini_extinguisher | -0.359 | 0.135 | 0.13 | 0.034 | no |
| overnight_1128/fetch/mini_extinguisher_1 | mini_extinguisher | -0.344 | 0.0 | 0.115 | 0.169 | no |
| retest_1129/fetch/mini_toolbox_3 | mini_toolbox | -0.282 | 0.195 | 0.053 | 0.0 | YES |
| overnight_1128/fetch/mini_toolbox_2 | mini_toolbox | -0.281 | 0.126 | 0.052 | 0.043 | YES |
| retest_1129/fetch/mini_toolbox_1 | mini_toolbox | -0.277 | 0.114 | 0.048 | 0.055 | no |
| retest_1129/fetch/mini_toolbox_2 | mini_toolbox | -0.276 | 0.055 | 0.047 | 0.114 | no |
| overnight_1128/fetch/mini_toolbox_3 | mini_toolbox | -0.31 | 0.0 | 0.081 | 0.169 | no |
| retest_1129/fetch/small_box_1 | small_box | -0.273 | 0.154 | 0.044 | 0.015 | no |
| overnight_1128/fetch/small_box_2 | small_box | -0.28 | 0.094 | 0.051 | 0.075 | no |
| overnight_1128/fetch/small_box_3 | small_box | -0.281 | 0.006 | 0.052 | 0.163 | no |
| smoke_1128f/cube/fetch/small_box_1 | small_box | -0.297 | 0.0 | 0.068 | 0.169 | no |

Reading: the two falls are the two LARGEST sideways moves among the toolbox approaches (0.195, 0.126 m; the feet ended 0.00 / 0.04 m
from the object's line, ~5 cm behind it), the three upright ones moved 0.114 / 0.055 / 0 m. Every can / cone / extinguisher survived,
also with 0.13-0.22 m sideways, because they are 13 cm further back. A cube survived 0.154 m (5 cm cube, lower than the swing apex
of a foot). **n = 5 toolbox approaches: consistent with the rear foot sweeping into it, not proven.** The earlier timing hint in
INC-20261129-04 (body-camera "drift" at t 51-55 s, overnight mini_toolbox_2) came from edge-truncated boxes (`truncated: true`,
position weight 0.25) whose centre moves when the box is cut by the image edge: it is not evidence of a motion before the turn.
The GT pose track added today (scripts/gt_track.py + the approach phase stamps) will show the real moment in the next retest.

## Proposal (not applied; decide after the GT-track retest)

1. **No sideways body motion near a small object.** In `_re_approach`: if the object is within ~0.10 m (x) of the rear-foot line
   (toolbox / cube zones) and the sideways error is > ~0.06 m (rear foot 0.169 - object half-width 0.06 - foot radius 0.015 - margin),
   first step FORWARD (away) until the object is >= 0.15 m behind the rear-foot line, correct sideways there, then back up straight.
2. **Correct the sideways error before the back-up**, while the object is still ~0.5 m in FRONT of the robot (after the turn, the
   map pose of the object gives the error): one strafe there, then a straight back-up; the re-approach after the back-up is then
   along x only (or a small sideways step <= 0.05 m).
3. Optionally a larger stand-off for tippy classes (mini toolbox: 9.5 cm tall, 80 g, high CoM) so the 180-degree turn's drift
   (10-17 cm) stays far from it.
4. Reply honestly when the wrist sees a lying object (measured height = another face size of the class) instead of "move it into
   the open" (INC-20261129-04).

Recommended first: 2 (removes the sideways move behind the robot for every class, no new parameters), then check with the GT track.

## Applied (2026-11-29, user decision): cap the sideways re-approach at 0.10 m

`gurdy_core/re_approach.py` (used by `RosFetchRobot._re_approach`): a sideways part <= 0.10 m is one move as before; a larger one is
split: step FORWARD (away) if the object is closer than the rear-foot line + 0.15 m, move purely sideways, come straight back
(x only) into the zone. Each move's steps are logged in the approach record (`re_approach[].steps`).

Why the x gap (and not a fixed-foot distance): overnight mini_toolbox_2 started 5.6 cm from a rear foot and both plans move the
object AWAY from the nominal foot point; what differs is how far behind the rear-foot line the object is while the body walks
sideways (the feet swing along y then). Replay of every committed approach (`python3 scripts/approach_replay.py`):

21 approaches; gap = smallest x distance object - rear-foot line during a sideways move (none = '-')

| try | class | re-approach moves | old gap (m) | new gap (m) | moves split | fell over (GT) |
|---|---|---|---|---|---|---|
| demo_bring_1128_gui4 | can | 1 | 0.121 | 0.289 | 1 | no |
| demo_bring_1128_t1 | can | 1 | 0.121 | 0.121 | 0 | no |
| overnight_1128/fetch/can_2 | can | 1 | 0.121 | 0.250 | 1 | no |
| overnight_1128/fetch/can_3 | can | 1 | 0.121 | 0.273 | 1 | no |
| overnight_1128/fetch/can_1 | can | 0 | - | - | 0 | no |
| overnight_1128/fetch/mini_cone_2 | mini_cone | 1 | 0.121 | 0.121 | 0 | no |
| retest_1129/fetch/mini_cone_1 | mini_cone | 1 | 0.121 | 0.121 | 0 | no |
| retest_1129b_r2/fetch/mini_cone_3 | mini_cone | 1 | 0.121 | 0.330 | 1 | no |
| overnight_1128/fetch/mini_extinguisher_2 | mini_extinguisher | 1 | 0.121 | 0.236 | 1 | no |
| overnight_1128/fetch/mini_extinguisher_3 | mini_extinguisher | 1 | 0.121 | 0.201 | 1 | no |
| overnight_1128/fetch/mini_extinguisher_1 | mini_extinguisher | 0 | - | - | 0 | no |
| overnight_1128/fetch/mini_toolbox_2 | mini_toolbox | 1 | 0.051 | 0.150 | 1 | YES |
| retest_1129/fetch/mini_toolbox_1 | mini_toolbox | 1 | 0.051 | 0.154 | 1 | no |
| retest_1129/fetch/mini_toolbox_2 | mini_toolbox | 1 | 0.051 | 0.051 | 0 | no |
| retest_1129/fetch/mini_toolbox_3 | mini_toolbox | 1 | 0.051 | 0.177 | 1 | YES |
| retest_1129b_r2/fetch/mini_toolbox_3 | mini_toolbox | 1 | 0.051 | 0.243 | 1 | no |
| overnight_1128/fetch/mini_toolbox_3 | mini_toolbox | 0 | - | - | 0 | no |
| overnight_1128/fetch/small_box_2 | small_box | 1 | 0.041 | 0.150 | 1 | no |
| overnight_1128/fetch/small_box_3 | small_box | 1 | 0.041 | 0.041 | 0 | no |
| retest_1129/fetch/small_box_1 | small_box | 1 | 0.041 | 0.185 | 1 | no |
| smoke_1128f/cube/fetch/small_box_1 | small_box | 0 | - | - | 0 | no |

fell: 2; old gap of the fallen: ['0.051', '0.051']; smallest NEW gap anywhere: 0.041; approaches whose plan changes: 12

Reading: the old one-move plan made EVERY toolbox approach go sideways at a 0.051 m gap (falls and survivals alike), so the gap is the
risk condition, not a predictor; the new plan moves sideways > 0.10 m only at >= 0.15 m. Whether that prevents the falls is NOT shown
by the replay: it needs a Gazebo retest with the GT pose track (none queued yet).

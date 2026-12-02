# VLA held-out grasp suite: FORMAT brief for the independent author

This brief is for the author of the held-out suite. The plan is `docs/results/vla_plan.md`, and its decision rule is fixed there.

The suite is written **before any demo is recorded**. It is committed alone, with its sha256 recorded, and it is never used for
training or tuning. The assistant does not open it. It sees only the sha256 and, after a run, a brief with totals.

## What one case is

A case is one grasp try in the Gazebo world `lab4_fetch`:

1. A small object lies on the floor at a pose you choose.
2. The robot is teleported so that the object is in the arm's grasp zone behind it, plus the offset you choose.
3. The grasp controller runs: either today's pipeline or the VLA.
4. Sim ground truth scores the try:
   - success = lifted at least 3 cm and held for 5 s;
   - otherwise slipped, dropped or missed;
   - each try also gets a knocked-over flag.

## File

Save it as `brain/eval/blind/vla_grasp_v1.yaml` and give the file to the user, who commits it. Write about 30 cases, for example
5 classes × 6. That number is a suggestion, not a rule.

```yaml
name: vla_grasp_v1
author: "<who wrote it>"                 # e.g. independent coach chat
written: 2026-12-03
cases:
  - id: g01                              # unique, any short string
    object: red_cube                     # one of the 8 lab4_fetch small objects (list below)
    offset: [0.03, -0.02]                # metres, object offset from the class grasp-zone centre in the robot frame
                                         #   (robot base frame: x forward, y left; the zone itself is ~0.24 m BEHIND the robot), each within [-0.05, 0.05]
    object_yaw_deg: 30                   # optional; rotation of the object about the vertical axis, -180..180
                                         #   (matters for small_box and mini_toolbox; ignored for symmetric ones)
    object_xy: [1.20, -1.10]             # optional; move the object to this map position (m) instead of its usual spot.
                                         #   Must be on the open floor, >= 0.6 m from walls / other objects (checked; rejected otherwise)
    note: "cube turned 30 deg, off-centre left"   # optional, free text
```

The objects you can use are the small objects in `lab4_fetch`, with their name and class:

| name | class |
|---|---|
| `red_cube`, `blue_cube` | small_box |
| `red_can`, `blue_can` | can |
| `orange_cone`, `green_cone` | mini_cone |
| `red_mini_extinguisher` | mini_extinguisher |
| `yellow_mini_toolbox` | mini_toolbox |

## Rules for the author

- Cover all 5 classes, roughly evenly.
- Vary three things: the offset (centre, the edges of ±5 cm, diagonals), the yaw (for small_box and mini_toolbox), and the
  position (`object_xy`, a few cases).
- Don't reuse the training offsets. The training demos use random offsets from seeds below 10000 and the default positions, so
  you don't need to know them. Simply never copy the three values that today's test uses: (0.03, 0.02), (-0.02, -0.03) and
  (0.04, 0.00).
- Each case needs only the fields above. Don't write expected outcomes: ground truth scores every case.
- The suite is spent after its first scored run. After that it is used only for regression.

## What happens with it

- The loader checks the file. It reports problems by case id only (unknown object, offset out of range, an `object_xy` that isn't
  free), and the assistant reads only those error lines.
- Both controllers (today's pipeline and the VLA) run every case twice on the same commit.
- The decision follows `vla_plan.md`: success at least +6 of 60 tries, no more knocked-over or dropped objects, 0 false "holding
  it" claims, at least 10 Hz within the VRAM budget, and an end-to-end fetch that is no worse.

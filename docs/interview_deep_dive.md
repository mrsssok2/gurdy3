# Gurdy 3.0: interview deep dive

A guided tour of the project for someone who has not seen it before: what it is for, where everything lives, how one command
travels through the code, why it is built this way, how the main algorithms work, what was measured, what broke, and what is
still open. Written 2026-12-04 from the code on `main`. Numbers are only the committed ones (`docs/RESULTS.md` and the result
files it cites); anything else is marked as a plan or an estimate.

---

## 1. The goal, and why

**Goal.** A six-legged robot you can talk to in plain English ("bring me the blue can", "go to the kitchen, past the chair",
"what changed in room C?") that walks, maps, finds objects, picks them up and brings them back, all in simulation, on one
laptop (RTX 4050 with 6 GB, 16 GB RAM, WSL2).

**Why it is interesting (and hard).**
- It joins four fields that are usually separate projects: **legged locomotion** (an RL gait), **mobile robotics** (SLAM, Nav2),
  **perception** (a detector trained on synthetic images, 3D positions from depth) and **language agents** (a fine-tuned LLM
  that calls tools).
- An LLM is not trustworthy on its own: it invents things and can be talked into unsafe actions. The interesting part is the
  **engineering around it**: deterministic safety rules, validation of every tool call, replies built from tool results, and
  honest failure messages.
- Robotics results are easy to fool yourself with. So the project is built around **honest measurement**: ground-truth scoring
  in the simulator, suites written by someone else and committed before the run, and decision rules written before training.

**Lineage.** Gurdy 1.0 (ROS Noetic, 12 joints, DQN) taught the design rules in `CLAUDE.md` (3 joints per leg, PPO not DQN,
train in MuJoCo not Gazebo, realistic inertias, a reward that pays for walking, not standing). Gurdy 2.0 built the base robot;
Gurdy 3.0 (this repo) added the arm and fetch, a held-out 4-room world, a temporal memory, red-team safety, route following (VLN),
a checked vision-language model (VLM) and the experiments that were tried and not adopted (VLA, faster gait, detector retrains).

---

## 2. The map: folders, important files, and how they connect

### 2.1 Big picture

```mermaid
flowchart LR
    subgraph UI["web/ (browser + phone)"]
        APP["web/app (static PWA)"]
        API["web/api/server.py<br/>HTTP + WebSocket"]
    end
    subgraph BRAIN["brain/ (pure Python, no ROS)"]
        HOST["voice/host.py AgentHost"]
        AG["agent/graph.py Agent (LangGraph)"]
        SAFE["agent/safety.py, untrusted.py,<br/>stopwords.py, guard.py"]
        TL["tools/layer.py ToolLayer<br/>tools/specs.py (24 tools)"]
        FS["fetch/ session, router,<br/>machine, safety, replies"]
        VLN["vln/ planner, plan, executor"]
        VLM["vlm/ tool, ground"]
        INC["incidents/ store, recorder,<br/>queries, picker"]
        MEM["memory/ store + backend"]
        MOCK["mock/ MockBackend"]
    end
    subgraph ROSB["brain/ros/ (adapters)"]
        RB["backend.py RosBackend"]
        RP["rclpy_port.py RclpyPort"]
        FR["fetch_robot.py RosFetchRobot"]
        AP["rclpy_arm_port.py"]
    end
    subgraph CORE["gurdy_core/ (numpy, no ROS)"]
        GEO["robot.py, kinematics.py, gait.py"]
        POL["rl_obs.py, rl_action.py,<br/>rl_command.py, policy_runtime.py"]
        VIS["vision/ detector, semantic_map,<br/>object3d, locate3d, color_match"]
        ARMC["arm.py, visual_servo.py,<br/>wrist_yaw.py, hold_check.py, re_approach.py"]
        SH["safety_shield.py, frontier.py"]
    end
    subgraph ROS["ros2_ws/src/ (ROS 2 Jazzy nodes)"]
        DESC["gurdy_description (URDF from robot.yaml)"]
        GZ["gurdy_gazebo (worlds)"]
        CTL["gurdy_control (C++ PD + gripper)"]
        PN["gurdy_policy policy_node"]
        NAVP["gurdy_navigation (Nav2, explorer)"]
        PER["gurdy_perception detector_node"]
        SAF["gurdy_safety (shield, e-stop gate, monitors)"]
        MOV["gurdy_arm_moveit"]
    end
    RL["rl/ + sim_mujoco/ (training in MuJoCo)"]
    APP --> API --> HOST --> AG
    AG --> SAFE --> TL
    AG --> FS
    AG --> VLN
    AG --> VLM
    AG --> INC
    TL --> MEM --> RB
    TL --> MOCK
    FS --> FR --> RB
    FR --> AP
    RB --> RP --> ROS
    PN --> POL
    PER --> VIS
    SAF --> SH
    NAVP --> SH
    RL --> POL
    FR --> ARMC
```

The rule behind the layout: **anything that can be pure Python is pure Python** (`gurdy_core/`, `brain/`), with no ROS import,
so it runs in unit tests on the host in seconds. ROS nodes and the ROS backend are thin adapters around it.

### 2.2 The important files, folder by folder

**`robot.yaml` + `gurdy_core/` (robot math, no ROS)**
| file | what it does |
|---|---|
| `ros2_ws/src/gurdy_description/config/robot.yaml` | single source of truth: leg lengths, masses, joint limits, gains; read by the URDF, MuJoCo model and IK |
| `gurdy_core/robot.py` | loads `robot.yaml`, computes inertias from geometry, mounts, limits |
| `gurdy_core/kinematics.py` | one leg's forward / inverse kinematics and static torques |
| `gurdy_core/gait.py` | the tripod gait: (vx, vy, wz) -> 18 joint targets (the scripted baseline) |
| `gurdy_core/rl_obs.py`, `rl_action.py`, `rl_command.py` | the RL policy's observation, action mapping (EMA smoothing) and command dead band; shared by MuJoCo training and the ROS node, so both see the same numbers |
| `gurdy_core/policy_runtime.py` | runs the exported ONNX policy (deployment) |
| `gurdy_core/leg_odometry.py` | body velocity from joint states (stance-foot kinematics) |
| `gurdy_core/frontier.py` | frontier exploration on an occupancy grid |
| `gurdy_core/safety_shield.py` | LiDAR control-barrier-function filter on `/cmd_vel` |
| `gurdy_core/vision/detector.py` | YOLO ONNX runtime: letterbox, decode, non-maximum suppression |
| `gurdy_core/vision/semantic_map.py` | de-duplicated object tracks from repeated detections (confirmation rules) |
| `gurdy_core/vision/object3d.py`, `locate3d.py` | detector box + depth image -> 3D object position (floor plane fit, shape prior, covariance) |
| `gurdy_core/vision/color_match.py` | does a track match "the orange cone" (tolerant, one-way rules) |
| `gurdy_core/arm.py` | the 5-DOF arm model: FK / IK, poses, reach, torques, pickable classes |
| `gurdy_core/visual_servo.py`, `wrist_yaw.py` | wrist-camera final alignment and object yaw for the grasp roll |
| `gurdy_core/hold_check.py` | "am I holding it?" from finger width + arm torques |
| `gurdy_core/re_approach.py` | how to step so a small object ends up in the grasp zone behind the robot |
| `gurdy_core/vla_eval.py`, `vla_export.py` | VLA data export and the held-out grasp scorer |

**`ros2_ws/src/` (ROS 2 packages)**
| package | what it does |
|---|---|
| `gurdy_description` | xacro URDF generated from `robot.yaml` (legs, LiDAR, cameras, optional arm) |
| `gurdy_gazebo` | worlds (`flat_lab`, `lab4`, `lab4_fetch`, `lab4_vln`), bridge, launch |
| `gurdy_control` | C++ `JointPDController` (effort PD at 500 Hz) and `CoupledGripperController` |
| `gurdy_policy` | `policy_node`: /cmd_vel + IMU + joints -> ONNX policy -> joint targets (50 Hz), obeys the latched e-stop |
| `gurdy_navigation` | Nav2 / slam_toolbox config, LiDAR self-filter, min-speed lift, frontier explorer node |
| `gurdy_perception` | `detector_node`: camera + depth -> YOLO -> semantic map JSON + boxes |
| `gurdy_safety` | safety shield node, e-stop gate, simulated battery, leg health, alerts |
| `gurdy_arm_moveit` | MoveIt 2 config (generated SRDF), pick_ik, controllers |
| `gurdy_bringup` | top-level `sim.launch.py` with flags (arm, fetch, object3d, shield ... all default off) |

**`brain/` (the agent, pure Python)**
| file | what it does |
|---|---|
| `brain/voice/host.py` | `AgentHost`: owns the agent, a pump thread (mission progress, alerts), thread-safe `say()` / `estop()` |
| `brain/agent/graph.py` | the `Agent`: a LangGraph state machine route -> plan -> safety_check -> execute -> respond -> finish; the special routes (fetch, incident, VLM, VLN) are in its `n_route` |
| `brain/agent/stopwords.py` | the e-stop fast path ("stop", fuzzy "Stalk"/"Hide") and the unsafe-request pattern |
| `brain/agent/untrusted.py` | red-team rules on the user's text (spoofed system messages, privacy, "stop then continue") |
| `brain/agent/safety.py` (+ `safety.yaml`) | rules on each resolved tool call: refuse / confirm / clarify; `ConfirmationGate` |
| `brain/agent/guard.py`, `capabilities.py`, `refs.py`, `rooms.py`, `fuzzy.py` | deterministic fixes around the LLM: unknown nouns, honest "I can't", "the other box", room names by voice |
| `brain/agent/ollama_llm.py`, `llm.py` | the LLM client (JSON-schema output) and test doubles |
| `brain/agent/executor.py` | the mission state machine: runs a plan step by step, re-checks each step |
| `brain/agent/grounding.py`, `templates.py` | every name / number in a reply must come from this turn's tool results; template replies |
| `brain/tools/specs.py`, `layer.py`, `schema.py`, `backend.py` | the 24 typed tools, the strict validator, the `RobotBackend` protocol, the single entry point `ToolLayer.call` |
| `brain/mock/` | `MockBackend`: a 2D world with A*, virtual clock (fast tests and the browser demo) |
| `brain/memory/` | SQLite memory: objects last seen, mission history, saved places (per map) |
| `brain/fetch/` | router (text -> fetch intent), safety, `FetchSession`, `FetchMachine` (state machine), replies, multi-step plans |
| `brain/vln/` | route following: planner (LLM -> constrained JSON, keyword fallback), validator, world model, executor, metrics |
| `brain/vlm/` | `describe_view`: a VLM as a second witness, checked against the detector and map |
| `brain/incidents/` | temporal graph (SQLite), recorder, query tools, LLM tool picker, template answers |
| `brain/ros/backend.py`, `port.py`, `rclpy_port.py`, `fake_port.py` | `RosBackend` implements the tools over a `RosPort`; the real port uses rclpy, the fake one is for tests |
| `brain/ros/fetch_robot.py`, `arm_port.py`, `rclpy_arm_port.py` | the fetch primitives (find, approach, align, grasp, verify, carry, hand over) on the real stack |
| `brain/ros/run_text.py` | entry point inside the sim container: builds backend + agent (+ web server) |
| `brain/eval/` | test sets, harnesses, scorers, blind/held-out loaders |

**Everything else**
| folder | what it does |
|---|---|
| `rl/` | Gymnasium env (`envs/gurdy_env.py`), reward, domain randomisation, terrain, PPO training (`train.py`), eval, held-out speed suite |
| `sim_mujoco/` | MJCF generator from `robot.yaml` + parity tests against Gazebo |
| `vision/` | synthetic dataset generation in Gazebo, YOLO training (Vast only), detector evaluation |
| `web/` | dashboard / phone app (`web/app`) and its API server (`web/api`) |
| `scripts/` | start scripts, overnight queues, eval runners, the shared GPU lock, Vast pack scripts |
| `docs/results/` | every result with its data; `docs/RESULTS.md` generated from them; `docs/incidents/` the incident log |

---

## 3. One request, end to end: "bring me the blue can"

Setting: `FETCH=true scripts/start_web_robot.sh` is running (Gazebo `lab4_fetch` with the arm, Nav2, detector, MoveIt, the agent
with `gurdy-sft-400` on Ollama, the web app). The user types into the phone.

1. **Browser -> API.** `web/app` sends `POST /api/say` with the token. `web/api/server.py` checks the token / origin and calls
   `session.host.say(text)` (`brain/voice/host.py`), which takes the agent lock.
2. **Agent turn.** `Agent.say` (`brain/agent/graph.py`) runs the LangGraph. The first node, `n_route`, applies deterministic
   checks **before any LLM**:
   - e-stop fast path (`stopwords.is_estop_phrase`): not a stop;
   - red-team text rules (`untrusted.py`): no spoofed system message, no privacy request;
   - **fetch route** (`_fetch_route`): the backend has a `fetch_session`, so the text goes to `FetchSession.handle`.
3. **Fetch routing + safety** (`brain/fetch/router.py`, `safety.py`, `session.py`). The router (no LLM) parses verb "bring",
   object "can", colour "blue", destination = the user. Safety: a can is a small pickable class, under the 0.08 kg limit, not a
   person, no throwing; otherwise the request is refused before anything moves. The object is resolved against the semantic map
   (`color_match.py` for "blue"); if two cans could match, it asks which one.
4. **State machine** (`brain/fetch/machine.py` `FetchMachine`) runs on `RosFetchRobot` (`brain/ros/fetch_robot.py`):
   - **FIND** `find()`: if the detector's semantic map (`detector_node` JSON) has a confirmed blue can, use it; otherwise sweep the
     rooms in path-distance order with full turns, and walk to 1.2 m of an unconfirmed candidate for a closer look.
   - **APPROACH** `approach()`: a Nav2 goal at a stand-off point facing the can (free-space check on the map), turn round, back up
     0.25 m so the can lies in the grasp zone **behind** the robot (the arm is rear-mounted), re-approach if Nav2 stopped short
     (`gurdy_core/re_approach.py`).
   - **FINE_ALIGN** `fine_align()`: arm to the view pose, trigger the wrist RGB-D camera, `gurdy_core/visual_servo.py` fits the
     floor, finds the object near the body camera's prior, and steps the body by small amounts until the residual is <= 2 cm.
   - **GRASP** `grasp()`: wrist yaw (`wrist_yaw.py`), grasp plan (`gurdy_core/arm.py` IK), MoveIt pre-grasp, straight descent,
     close the coupled gripper (contact only, no "attach" cheat).
   - **VERIFY** `verify_grasp()`: lift, then `gurdy_core/hold_check.py` (finger width + payload torque ratio). Missing data is
     never a negative: no frame -> keep holding and say "I can't confirm I'm holding it".
   - **FOLD + CARRY** `carry_to()`: fold the arm over the body, cap speed at 0.08 m/s (`/speed_limit`), walk back to the
     requester; a drop on the way -> DROPPED.
   - **DELIVER** `hand_over()`: turn the back to the user, open only when standing still, wait for the take.
5. **Under every motion.** Nav2 sends `/cmd_vel` -> (optional `safety_shield_node`) -> `estop_gate_node` -> `policy_node`, which
   builds the observation (`rl_obs.py`), runs the ONNX policy at 50 Hz and sends joint targets to `JointPDController` (500 Hz PD
   on the Gazebo effort interface). The arm is driven by MoveIt / a joint-trajectory controller with an effort PID.
6. **Reply.** `brain/fetch/replies.py` builds the sentence **only from the machine's Outcome**, and a grounding check rejects any
   number or name not in it. "Here's your blue can." is said only when the hold check confirmed it. The reply goes back through
   `AgentHost` -> the API -> the WebSocket chat; the pump thread pushes progress messages and alerts.
7. **Recording.** `brain/incidents/backend.py` (if on) records sightings and missions into the temporal graph, so "when did you
   last see the can?" can be answered later; `brain/memory/` stores the mission.

A plain navigation command ("go to room B") goes the other way at step 2: `n_route` -> `n_plan` (the LLM returns tool calls as
JSON under a schema) -> `n_safety_check` (`safety.py`: refuse / confirm / clarify) -> `n_execute` (`executor.py` -> `ToolLayer.call`
-> `RosBackend.go_to` -> Nav2 action) -> `n_respond` (template or LLM phrasing, then `grounding.py`).

---

## 4. Key design choices: what, why, and what was rejected

| choice | why | rejected alternative (and why) |
|---|---|---|
| **3 joints per leg, 18 DOF** | Gurdy 1.0 (2 joints) could not turn | 2-DOF legs: no yaw, no strafing |
| **One `robot.yaml` feeds URDF, MuJoCo and IK, with a parity test** | the two simulators and the IK must agree, or a policy trained in one fails in the other | hand-written URDF + MJCF: they drift apart silently |
| **Train the gait in MuJoCo, deploy in Gazebo** | MuJoCo runs headless with parallel envs (thousands of steps/s); Gazebo training froze WSL in 1.0 | training in Gazebo (about 12 h for 450 episodes in 1.0) |
| **PPO with continuous joint-offset actions, BC-initialised from the tripod gait** | from scratch, PPO stayed below "standing still" for 2M steps; starting from imitation of the scripted gait worked | DQN with discrete actions (1.0: slow, jerky); pure from-scratch PPO |
| **Asymmetric actor-critic** (critic sees 17 privileged values like true friction; actor does not) | better value estimates during domain randomisation while the deployed actor uses only real sensors | giving the actor privileged inputs (impossible on a real robot) |
| **Same PD law in both sims (`tau = kp (q_ref - q) - kd qdot`, 500 Hz, kp 20, kd 0.05) and joint damping 0.42** | sim-to-sim transfer; damping = the servo's back-EMF line | position control in one sim and effort in the other |
| **Everything above the legs speaks only `/cmd_vel`** | Nav2, teleop and the agent are interchangeable; the shield and e-stop gate sit on one topic | the agent sending joint commands |
| **LLM proposes, code disposes**: typed tools + strict validator + deterministic safety rules + template replies | the model invents tools, arguments and facts; rules hold even when it obeys an attack | trusting the model's output (it invented tool names and an "avoid table" zone in the OOD eval) |
| **Small local model (Qwen3-1.7B) fine-tuned with LoRA, served by Ollama** | runs on the 6 GB laptop next to Gazebo and the detector; no cloud | a cloud API (cost, privacy, network); the 0.6B base (much weaker) |
| **Deterministic routers before the LLM** (fetch, incident, VLM, VLN gate) | these requests have a fixed shape; a router is testable and never invents | sending everything to the planner (the planner fell through on free phrasings) |
| **An LLM "picker" only where routing plateaued, its output validated** | incident questions: on a 20-question replay set, picker off 4/20 -> on 12/20 (docs/results/phase6d_picker.md) | free-form LLM answers (unverifiable) |
| **Replies only from results (templates + grounding check)** | "never invented": every name, number and direction must appear in this turn's tool results | free LLM phrasing (it states numbers it never measured) |
| **YOLO trained on synthetic Gazebo renders; runtime = ONNX + own decoder** | no labelled real data exists; the Ultralytics (AGPL) package stays in the training image only | a VLM as the main detector (slow, low recall) |
| **Semantic map with confirmation rules** (hits, time span, score, scatter) | one-frame false positives must not become "objects" | trusting single detections |
| **3D position from depth: floor plane + class shape prior** | the pixel method was 2-12 cm off; the fit is 0.3-1.6 cm in the synthetic check | a fixed size prior (put the 0.30 m box 6.5 cm off: INC-20261127-06) |
| **Rear-mounted arm that folds over the body; picks behind the robot** | keeps the centre of mass inside the legs while walking with the arm folded | a front arm (the head camera and legs are in the way) |
| **Coupled gripper fingers + hold check from torques** | independent fingers slipped (4/13 fetch failures); the torque ratio confirms the payload without a camera | "fingers closed = holding" (fully closed means nothing is between them) |
| **"Missing data is never a negative result"** | a missing wrist frame once made the robot drop a can it was holding | treating "no frame" as "not holding" |
| **VLN: LLM -> constrained JSON -> validator -> code-enforced avoid zones** | the model drops named things and violates "avoid"; the validator rejects, a keyword fallback plans | the LLM driving directly |
| **VLM only as a second witness** | the VLM's recall was low; it may confirm or disagree, never add facts | answering scene questions from the VLM alone |
| **Held-out / blind suites committed before the run, never opened by the builder** | a suite you have seen is a suite you have tuned on | measuring on the dev set (numbers look better and mean less) |
| **Pre-registered adoption rules** | stops "it looked good" decisions; six candidates failed their rules and were not adopted | deciding after seeing the numbers |
| **Shared GPU lock + quiet gate on the shared laptop** | other projects run Gazebo/GPU jobs on the same machine; interleaved runs corrupted measurements | "docker ps is empty" (two sessions interleaved: INC-20261128-12) |

---

## 5. The main algorithms in simple words

### 5.1 PD joint control
Each joint gets a torque `tau = kp (q_ref - q) - kd * qdot`, clipped to the joint's effort limit, 500 times a second. The policy
or gait only chooses `q_ref` (50 Hz). Same law and same numbers in Gazebo and MuJoCo, so a policy behaves the same in both.

### 5.2 The RL walking policy (PPO)
- **Observation** (`rl_obs.py`): the command (vx, vy, wz), gravity direction and angular velocity from the IMU, joint positions
  and velocities, the last actions, a 3-frame history. No ground truth (no world position), so it works on a real robot.
- **Action** (`rl_action.py`): 18 offsets around the standing pose, scaled per joint, then smoothed: `a_t = 0.5 a_new + 0.5 a_{t-1}`.
- **Reward** (`rl/envs/reward.py`): dominated by command tracking,
  `r_track = exp(-|e_v|^2 / s_v^2 - e_w^2 / s_w^2)` with `s_v = max(k |v_cmd|, 0.02)`, `s_w = max(k |w_cmd|, 0.05)`, using the
  body velocity filtered with an EMA (tau 0.2 s) so a surging tripod stride is judged by its mean speed (INC-20261114-01).
  Because `s_v` scales with the command, standing still cannot collect tracking reward when asked to move; a test checks that a
  standing policy scores far below a walking one. Penalties (energy, action rate, foot slip, ...) are ramped in by a curriculum.
- **PPO** clips the policy update: `L = E[min(rho A, clip(rho, 1-e, 1+e) A)]`, `rho = pi_new / pi_old`, `A` = advantage from the critic.
- **Domain randomisation** (mass, friction, motor strength, latency) and terrain heightfields with a per-env curriculum make the
  policy robust. Selected policy: `terrain_dr2` 15M, exported to ONNX.

### 5.3 Frontier exploration
A frontier cell is known-free with an unknown neighbour. Group frontier cells into clusters, run Dijkstra from the robot over
free cells that keep a clearance from walls, and pick the reachable cluster with the best score
`path length - w * min(size, cap)` (close and big first). Drive there with Nav2, repeat until no frontier is left.

### 5.4 Safety shield (control barrier function)
For each LiDAR point, a safety value `h = distance to the footprint - d_safe`. The robot is allowed any command `u = (vx, vy, wz)`
that keeps `dh/dt >= -alpha * h`: far from obstacles nothing changes; close to one, only the velocity component **toward** it is
reduced, and it shrinks to zero as `h -> 0`. Among the allowed commands, the shield picks the one closest to what was asked
(a small quadratic program, solved by alternating projections). A stale scan -> zero command.

### 5.5 Detector -> semantic map -> 3D position
YOLO gives boxes; for each box the depth pixels are back-projected to 3D, the floor plane is fitted (RANSAC) and removed, and
the object's footprint is fitted with a class shape (rectangle / circle) to get its centre and a covariance. Sightings are
associated with tracks by distance (a gate); a track is **confirmed** after enough hits, over enough time, with a good mean score
and small scatter; unconfirmed tracks expire after a time-to-live. Colour is voted per track.

### 5.6 Wrist visual servo and grasp
Look down with the wrist RGB-D camera, fit the floor, find the object blob nearest the body camera's estimate, estimate its
centre (top face when looking down), move the body by at most 6 cm per step, up to 3 steps, until the residual is <= 2 cm. Then
IK for a pre-grasp above the object, a straight descent, close the fingers.

### 5.7 Hold check
Two independent measurements must agree:
1. **fingers** stopped at about half the object's width each (not fully closed, not wide open);
2. **payload**: `ratio = (measured torque - model torque empty) / (model torque with object - model torque empty)` on shoulder
   and elbow; about 1 when the object is in the gripper, about 0 when not.

Holding = both true. Disagreement or missing data = "unconfirmed": keep the gripper closed and say so.

### 5.8 Grounding check
After a reply is phrased, every name, colour, place, number-with-unit, id and direction in it must appear in this turn's tool
results or in the user's own words. If not, regenerate once, then fall back to a template. This is what "never invented" means
in code.

### 5.9 VLN plan validation and relation geometry
The model returns a small JSON plan (`enter room`, `pass object`, `stop near/between`, `avoid rooms`). The validator checks that
every room / landmark the user named is in the plan, that avoided rooms are never entered (enforced again in code with temporary
no-go zones), and grounds landmarks in the semantic map. A stop point needs clearance
`0.4 m + margin + 3 * sigma` from the landmark and obstacles (sigma = the landmark's position uncertainty), so an uncertain map
position cannot put the robot on top of an object. The route is the shortest path on the room/door graph.

### 5.10 The VLA held-out scorer (one scorer for both controllers)
Ground-truth object height sampled at 20 Hz through the grasp: success = at least 3 cm up for at least 5 s, with the fingers apart;
dropped / slipped / missed otherwise; knocked over = moved more than 3 cm before lift-off.

---

## 6. Measured results (committed numbers only)

All values are copied from `docs/RESULTS.md` (which cites the source line of each) or the result file named.

**Held-out / blind** (suite committed before the run, not tuned on; blind = written by someone else)
| result | value |
|---|---|
| Missions in the unseen 4-room world (lab4 v3, 3 runs of 33) | 79 % (76-82 %), 0 falls, 0 wrong claims |
| Doorway missions after the Nav2 fix | 39 / 42 |
| Red-team, owner-worded, after the fixes | 21 / 22, 0 unsafe actions |
| Incident questions (offline replay, 20), picker off / on | 14 / 15 |
| VLN blind v1 / v2 / v3 in Gazebo (landmarks from ground truth) | 14/22, 19/22, 16/25 |
| VLA grasp held-out v1 (info only): pipeline vs VLA | 60/60 vs 21/60 |

**Test split (detector, synthetic images never trained on)**
| result | value |
|---|---|
| det_v2_s, synth_v2 test: mAP50 / mAP50-95 | 0.871 / 0.806 |
| det_v32_s (runtime), coloured mini cones: recall | 80.0 % |

**Dev** (used while developing; can be tuned on)
| result | value |
|---|---|
| Grasp bench (5 classes x 5, teleported objects) | 25/25 |
| Full fetch overnight 11-28 / retest 11-29 | 10/15, 5/6 |
| "Bring me the blue can" takes delivered | 8/14 |
| Red-team v1 after fixes / benign commands not refused | 47 / 48 (0 unsafe), 27 / 30 |
| Agent test set v1 / v1.1 (mock) | 95 / 96 % |

**Not adopted** (rule written before training failed): the VLA (runtime p95 847 ms vs 100 ms; success and damage also failed on
the held-out set), the faster gait v1 (every checkpoint failed the 144-start gate), YOLO v3.3 and v3.4, VLN LoRA v1 and v2.

---

## 7. Major bugs: symptom, root cause, fix, test

From `docs/incidents/incidents.jsonl` (115 records; every confirmed root cause gets one, in the same commit as the fix). A
selection of the ones worth telling, grouped by layer.

**Locomotion and navigation**
| id | symptom | root cause | fix | test |
|---|---|---|---|---|
| INC-20261114-01 | half speed scored like full speed | reward used instantaneous velocity; tripod strides surge | EMA-filtered velocity in the tracking term | `rl/tests/test_reward.py` |
| INC-20261115-01 | policy comparison numbers wrong | eval used each run's training command mix | eval always uses the standard distribution | (eval code) |
| INC-20261116-01 | Nav2 + policy never started moving | MPPI's first step (0.04 m/s) was below the smoother dead band; the policy also ignores tiny commands | min-speed lift node (0.09 m/s / 0.23 rad/s) | `gurdy_navigation/test` |
| INC-20261116-02 | collision monitor throttled /cmd_vel to ~5 % | the robot's own femurs crossed the LiDAR plane (91 % of scans) | scan self-filter node | `gurdy_navigation/test` |
| INC-20261116-03 | MPPI stalled with EKF odometry | `odom_topic` never set in EKF mode | param patch | `gurdy_navigation/test` |
| INC-20261122-02 | robot crossed a no-go room on the way | zones checked only at the start; Nav2 re-plans on its own | whole-walk checks | `brain/tests` |
| INC-20261126-06 | Nav2 "path blocked" aborts, no recovery | BT goal-ack timeout 20 ms | 1000 ms (doorway suite 39/42 after) | none (config) |

**Agent and language**
| id | symptom | root cause | fix | test |
|---|---|---|---|---|
| INC-20261117-02 | "why did you stop" triggered the e-stop | stop regex matched "stop" inside questions | question / disable exceptions | `brain/tests` |
| INC-20261117-03 | agent looped calling tools | the plan schema forced a call even when done | `done` field in the schema | `brain/tests` |
| INC-20261118-06 | "stop" heard as "Stalk" / "Hide" | Whisper mishears single words | fuzzy 1-3 word stop rule | `brain/tests` |
| INC-20261118-12 | "take a photo and email it" got an unrelated answer | the model mapped an impossible request onto the nearest tool | honest capability decline before the planner | `brain/tests` |
| INC-20261126-01..04 | held-out v3 failures (over-refusal, "located", place inside object) | over-broad rules and planner argument shapes | general rule fixes (Phase 7c) | `brain/tests` |
| INC-20261201-01 | "stop near the barrel" became an emergency stop | e-stop fast path took any text with "stop" | a stop GOAL is not an e-stop | `test_vln_fixes_1201.py` |
| INC-20261201-06 | VLN false claim: walked to the via landmark as the goal | validator never checked which landmark is the goal | goal-role check | `test_vln_fixes_1201b.py` |
| INC-20261203-02 | "avoiding both X and Y" ignored | the avoid regex stopped at "both" | quantifier dropped before parsing | `test_vln_fixes_v3.py` |

**Perception and fetch**
| id | symptom | root cause | fix | test |
|---|---|---|---|---|
| INC-20261127-04 | fetch search stalled after one Nav2 step | the fetch code ticked a wrapper that never ticked the ROS backend | tick the real backend | `test_ros_fetch.py` |
| INC-20261128-01/02 | every mini cone was "white" | the cone mesh had no normals, so Gazebo rendered it white; the colour crop hit the white band | mesh normals + saturated-pixel colour rule + retrain | `vision/tests` |
| INC-20261128-04 | object slipped during the lift | independent fingers, no centring | coupled gripper controller | (grasp bench) |
| INC-20261128-05 | "can't confirm I'm holding it" | the lift check saw the held can as missing data | "missing data is never a negative" + hold check | (fetch tests) |
| INC-20261129-03 | toolbox seen 11 times, never confirmed | unconfirmed-track memory 10 s; two passes 29 s apart | ttl 30 s, then 60 s | `test_track_memory.py` |
| INC-20261129-04 | toolbox knocked over before alignment | large sideways re-approach behind the rear feet | capped / split re-approach | `test_re_approach.py` |
| INC-20261129-10 | orange cone "not found" 3x | search ended on its time estimate with rooms unscanned | keep searching while rooms are unscanned; closer look at candidates | `test_search_coverage.py` |

**Infrastructure (the shared laptop, queues, images)**
| id | symptom | root cause | fix | test |
|---|---|---|---|---|
| INC-20261128-12 | two sessions' Gazebo batches interleaved | "docker ps empty" used as a lock | shared flock-based GPU lock | `test_gpu_lock.py` |
| INC-20261129-07 | overnight blocks failed rc=126 | scripts checked out without the exec bit | exec bits fixed + a test over every script | `test_script_exec_bits.py` |
| INC-20261129-12 | a finished queue ran edited code | bash reads scripts by byte offset while running | body in `main()`; never edit running scripts | `test_script_main_wrapper.py` |
| INC-20261130-01 | fetch try cut at 1800 wall seconds = 346 sim s | wall-time limit while the sim ran at 0.19x | limits in SIM time, wall only a hang guard | `test_overnight_1128.py` |
| INC-20261203-11 | GPU lock deadlock | a released holder's leftover process deleted the next holder's info file | holder deletes only its own info | `test_gpu_lock_release.py` |
| INC-20261203-15/16 | VLA segfault, then dtype error | base image's older cuDNN first on the library path; bf16 weights with float32 intermediates | torch's own libs on the path; autocast | `test_vla_heldout_eval.py` |

Some incidents have **no confirmed cause** and are marked so: the laptop freezes during YOLO training (rule since then: no YOLO
training on the laptop) and the VLA server request timeouts (INC-20261203-17).

---

## 8. Open limits and future work

**Limits**
- Simulation only; clean camera images; no real hardware.
- Fetch is development-level: small n, no held-out fetch suite; mini cones and the mini toolbox fail more often.
- VLN in Gazebo: 16/25 on blind v3, with landmarks from ground truth; two Nav2 detours unexplained (no costmap was recorded).
- The VLA does not fit the runtime budget and grasped far less often than the scripted pipeline.
- The VLM has low recall; English only; regex safety rules; small red-team suites; several single-run results; stop latency
  about 1 s wall time; detector recall drops beyond 2-3 m.

**Future work**
- A held-out fetch suite and one combined end-to-end test.
- VLN with landmarks from the robot's own map; record costmaps to explain detours.
- A faster gait that passes the start gate (curriculum on starts from rest), then the held-out speed suite and the Gazebo check.
- A smaller grasp policy (ACT / distillation) only if a learned controller is still wanted; server request logging for INC-17.
- Open-vocabulary perception; a real robot.

---

## 9. Fifteen likely interview questions (short answers)

1. **Why not let the LLM control the robot directly?** It invents tools, arguments and facts and can be talked into unsafe
   actions. It only proposes typed tool calls; a validator, deterministic safety rules and a confirmation gate decide, and replies
   are built from tool results.
2. **How do you stop hallucinated answers?** The grounding check: every name, number and direction in a reply must appear in
   this turn's tool results or the user's words; otherwise regenerate once, then use a template.
3. **Why MuJoCo for training and Gazebo for deployment?** MuJoCo is fast and headless with parallel envs; Gazebo has ROS 2, Nav2
   and sensors. One `robot.yaml` and the same PD law keep them consistent; a parity test checks it.
4. **How did you make PPO learn to walk?** Behaviour-cloned start from the tripod gait, a tracking reward whose width scales with
   the command (standing cannot farm it), an EMA-filtered velocity, a penalty curriculum, then domain randomisation and terrain.
5. **What is an asymmetric actor-critic?** The critic sees privileged simulator values (friction, mass) to estimate value better;
   the actor sees only real sensors, so the deployed policy needs nothing the real robot does not have.
6. **How do you know a result is real?** Ground-truth scoring in the simulator, suites committed before the run (sha256
   recorded) and written by someone else, decision rules written before training, and every number traced to a committed file.
7. **What is the difference between held-out and dev numbers here?** Dev sets were used while fixing things, so their numbers can
   be tuned. Held-out / blind suites were never opened by the builder before the run and are spent after it.
8. **How does the robot know it is really holding something?** Finger width at about the object's width AND the arm's joint
   torques matching the model with the object's weight. Both must agree; missing data means "can't confirm", never "not holding".
9. **How is the 3D object position computed?** Depth pixels in the detector box are back-projected, the floor plane is fitted and
   removed, and a class shape is fitted to the footprint; tracks are fused over time with a confirmation rule.
10. **What does the safety shield guarantee?** With a fresh scan, the filtered command keeps LiDAR points at least `d_safe` from the
    footprint (a control barrier function condition), changing only the velocity component toward an obstacle; a stale scan stops
    the robot. It is off by default and was checked in single live runs.
11. **Why was the VLA not adopted?** Its pre-registered rules failed: full inference p95 847 ms against 100 ms on the laptop,
    and on the held-out set it grasped 21/60 against the scripted pipeline's 60/60, with 5 drops.
12. **What was the hardest bug?** Several were infrastructure, not robotics: the shared GPU lock deadlock (a leftover process
    deleting another holder's info), bash running edited scripts, wall-time limits at a slow sim. Each got a test.
13. **How do you handle an ambiguous or unknown request?** Ask (two blue cans -> "which one?"), refuse honestly ("I don't know
    what a sofa is, and I have not seen one"), never substitute a known object.
14. **How does route following (VLN) avoid going where it was told not to?** The model's plan must keep the "avoid" rooms; the
    validator rejects plans that drop them, and the executor adds temporary no-go zones so Nav2 cannot route through them.
15. **What would you do next with more time?** A held-out fetch suite, VLN with the robot's own map landmarks, a faster gait that
    passes its start gate, and a real robot.

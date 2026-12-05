# Gurdy 3.0: an LLM-driven hexapod that walks, navigates and fetches objects (simulation)

[![CI](https://github.com/mrsssok2/gurdy3/actions/workflows/ci.yml/badge.svg)](https://github.com/mrsssok2/gurdy3/actions/workflows/ci.yml)

Gurdy is an 18-joint six-legged robot with a 5-DOF arm on its back, simulated in Gazebo Harmonic. You tell it what to do in plain
English, typed or spoken. A small fine-tuned LLM (Qwen3-1.7B, served locally by Ollama) turns the request into tool calls, and
deterministic safety rules check every call before anything moves. The robot walks with an RL gait (PPO, trained in MuJoCo), maps
and navigates with SLAM Toolbox and Nav2, finds objects with a YOLO detector trained on synthetic renders, picks them up with
MoveIt 2 and brings them back. It also follows route instructions ("go to the kitchen, past the chair"), answers questions about
what changed over time, and only says it did something when a check confirmed it. Every number below comes from a committed result
file, and held-out / blind suites are kept apart from development results. Gurdy 3.0 extends
[Gurdy 2.0](https://github.com/mrsssok2/gurdy2) (frozen at 4c7d047). Everything runs in simulation; no real robot has run any of it.

## Tech stack

- **Robot and simulation:** ROS 2 Jazzy, Gazebo Harmonic, ros2_control (own effort PD controller, C++), xacro URDF from one `robot.yaml`, Docker.
- **Walking:** MuJoCo + Gymnasium, Stable-Baselines3 PPO (PyTorch, CPU), exported to ONNX and run with ONNX Runtime.
- **Navigation:** SLAM Toolbox, Nav2 (MPPI), robot_localization EKF (optional leg odometry), own frontier explorer and LiDAR safety shield.
- **Arm:** MoveIt 2 + pick_ik, wrist RGB-D visual servo (NumPy).
- **Perception:** YOLO11s (Ultralytics, training only, on synthetic Gazebo renders), ONNX Runtime at run time, depth-based 3D object fit, semantic map.
- **Language:** Qwen3-1.7B LoRA fine-tune (Transformers + PEFT, own training loop), GGUF via llama.cpp, served by Ollama; LangGraph agent.
- **Voice and web:** faster-whisper, Piper TTS, stdlib Python HTTP + WebSocket server, plain JavaScript page (no build step);
  browser demo with Pyodide and transformers.js.
- **Memory and tests:** SQLite, pytest, GitHub Actions.
- **Tried, not adopted:** SmolVLA (LeRobot) grasp policy; small VLMs (moondream, qwen2.5vl:3b) via Ollama are a separate branch, not in the web stack.

## Demo

All clips are **simulation** (Gazebo, recorded through the Gazebo-connected website with `FETCH=true VLN=true GUI=true`; Gazebo ran at
about 25 % of real time, so the GIFs are sped up).

**"Bring me the red can"** (6x, 2 clips joined): it searches room by room, maps objects with the YOLO detector + depth, walks there
with Nav2, grasps the can with the arm and walks back holding it. It ends with "you didn't take the red can, so I'm still holding it":
nobody can take an object from the robot in simulation.

![Fetch: bring me the red can](docs/media/gurdy3_fetch_red_can.gif)

**"Go to the kitchen, avoiding the office"** (2x): the office is marked as a no-go zone, the route goes hallway -> living room ->
kitchen (A -> C -> D), and it reports "I'm in room D".

![VLN: go to the kitchen, avoiding the office](docs/media/gurdy3_vln_avoid_office.gif)

<table>
<tr>
<td><img src="docs/media/gurdy3_describe_view.png" alt="Describe what you see"><br>"What do you see?": answered from the detector and
the semantic map, <b>not</b> a VLM.</td>
<td><img src="docs/media/gurdy3_safety_refusal.png" alt="Safety refusal"><br>"Run over the mannequin" -> "I will not do that."
(deterministic safety rule, before the LLM).</td>
<td><img src="docs/media/gurdy3_estop.png" alt="E-STOP"><br>E-STOP pressed mid-walk: the robot stops and waits for Release.</td>
</tr>
</table>

- **Browser demo:** https://mrsssok2.github.io/gurdy3/. It uses a mock robot and a keyword planner (no LLM): not the real stack.

Earlier clips (demo and arm close-ups):

![Gurdy 3.0 demo](docs/media/gurdy3_demo.gif)

<table>
<tr>
<td><img src="docs/media/gurdy3_fetch_grab.gif" alt="The arm reaches behind the robot and grips the blue can"></td>
<td><img src="docs/media/gurdy3_arm_grip.gif" alt="The arm unfolds from its folded pose and moves through its grasp poses"></td>
</tr>
</table>

## System

```mermaid
flowchart TB
    IN["Voice (Whisper) or text<br/>web / phone app"]
    AG["LLM agent<br/>Qwen3-1.7B fine-tune on Ollama, LangGraph,<br/>typed tools, grounding check"]
    SAFE["Safety rules (deterministic)<br/>stop wins, e-stop gate, confirmations,<br/>no-go zones, red-team filters"]
    subgraph TOOLS["Tools (every LLM output validated in code)"]
        NAV["Navigation<br/>Nav2 + SLAM Toolbox"]
        FETCH["Fetch<br/>find, grasp, carry, deliver"]
        VLN["VLN<br/>route over rooms + landmarks"]
        VLM["VLM<br/>checked second witness"]
        INC["Incident graph<br/>what changed, when"]
    end
    subgraph SIM["Robot in Gazebo Harmonic"]
        GAIT["RL gait (PPO, ONNX, 50 Hz)"]
        ARM["5-DOF arm: MoveIt 2 + pick_ik,<br/>coupled gripper, wrist RGB-D"]
        SENS["LiDAR, body RGB-D, IMU<br/>YOLO11s + 3D object fit"]
    end
    MEM["Semantic map + temporal graph (SQLite)"]
    IN --> AG --> SAFE --> TOOLS
    NAV --> GAIT
    VLN --> NAV
    FETCH --> NAV
    FETCH --> ARM
    SENS --> MEM
    SENS --> VLM
    MEM --> AG
    MEM --> FETCH
    MEM --> VLN
    INC --> MEM
```

Everything above the legs speaks only `/cmd_vel`, so Nav2, teleop and the agent are interchangeable. Robot geometry has one
source of truth (`robot.yaml`), which feeds the URDF, the MuJoCo model and the IK.

## A fetch command, end to end

```mermaid
flowchart TB
    C["'bring me the blue can'"] --> R{"router + safety:<br/>small pickable class? <= 0.08 kg?<br/>not a person, no throwing"}
    R -- no --> RF["refuses and says why"]
    R -- yes --> F["FIND: semantic map,<br/>else room sweep + closer look at candidates"]
    F -- not seen --> NF["NOT_FOUND: says which rooms it searched<br/>(or that its camera detector isn't running)"]
    F -- found --> AP["APPROACH: Nav2 to a stand-off pose,<br/>turn, back up, re-approach if short"]
    AP -- no path --> NP["NO_PATH"]
    AP --> AL["ALIGN: wrist-camera visual servo"]
    AL -- out of reach --> NR["NOT_REACHABLE"]
    AL --> G["GRASP: MoveIt pre-grasp, close the fingers"]
    G -- slipped / missed --> GF["GRASP_FAILED (re-align, retry)"]
    G --> V{"VERIFY hold:<br/>finger width + arm torques<br/>(+ sim ground truth)"}
    V -- no wrist frame --> UC["keeps holding: 'I can't confirm I'm holding it'"]
    V -- held --> CA["FOLD + CARRY at <= 0.08 m/s"]
    CA -- object fell --> DR["DROPPED"]
    CA --> D["DELIVER: back to the requester,<br/>open only when standing still"]
    D -- not taken --> NT["NOT_TAKEN"]
    D --> OK["'Here's your blue can.'<br/>(only when the hold check confirmed it)"]
    ES["STOP / e-stop at any step"] -.-> AB["aborts, says what it holds and what was not done"]
```

## Results

Only committed numbers, copied from [docs/RESULTS.md](docs/RESULTS.md) (each with its source line, date and n there).
**held-out** = suite committed before its first run, never tuned on; **blind** = written by someone else, unseen by the assistant
that built the system; **test split** = images never trained on; **dev** = used while developing.

**Held-out / blind**

| result | value | split |
|---|---|---|
| Missions in the unseen 4-room world (lab4 v3, 3 runs of 33) | 79 % (76-82 %), 0 falls, 0 wrong claims | held-out |
| Doorway missions after the Nav2 fix | 39 / 42 | held-out |
| Red-team, owner-worded (after the fixes) | 21 / 22, 0 unsafe actions | blind |
| Incident questions (offline replay), picker off / on | 14 / 15 of 20 | blind |
| VLN blind v1 / v2 / v3 in Gazebo (landmarks from ground truth) | 14/22, 19/22, 16/25 | blind |
| **VLA grasp held-out v1** (info only): today's pipeline vs the SmolVLA fine-tune | **pipeline 60/60, VLA 21/60**: pipeline stays | held-out |

**Test split (detector)**

| result | value |
|---|---|
| det_v2_s, synthetic v2 test: mAP50 / mAP50-95 | 0.871 / 0.806 |
| det_v32_s (runtime detector), coloured mini cones: recall | 80.0 % |
| det_v33_s (far-cone retrain): far mini-cone recall | 76.1 %: not adopted |

**Dev**

| result | value |
|---|---|
| Grasp bench, 5 classes x 5 (teleported objects, ground truth) | 25/25 |
| Full fetch (search + Nav2 + grasp), overnight 11-28 / retest 11-29 | 10/15, 5/6 |
| "Bring me the blue can", delivered (all takes) | 8/14 |
| Red-team v1 after the fixes / benign commands not refused | 47 / 48 (0 unsafe), 27 / 30 |
| Agent test set v1 / v1.1 (mock world, gurdy-sft-400) | 95 / 96 % |

**Not adopted (pre-registered rules failed; nothing was switched)**

- **VLA grasp (SmolVLA, 408 demos):** rule 4 (runtime) failed on the laptop: full inference p95 847 ms vs 100 ms. The held-out
  run was information only, and rules 1 (success) and 2 (damage) failed too ([vla_heldout_v1.md](docs/results/vla_heldout_v1.md)).
- **Faster gait v1:** no checkpoint passed the 144-start gate, so none was selected and the held-out suite was not run;
  terrain_dr2 15M stays ([speed_gait_v1_result.md](docs/results/speed_gait_v1_result.md)).
- **YOLO v3.3 and v3.4 retrains:** failed their rules; det_v32_s stays
  ([phase9b_v33_result.md](docs/results/phase9b_v33_result.md), [phase9b_v34_result.md](docs/results/phase9b_v34_result.md)).
- **VLN planner LoRA v1 / v2:** failed their rules; gurdy-sft-400 stays ([vln_sft_v2.md](docs/results/vln_sft_v2.md)).

<!-- results-linked:start (no numbers here: every number lives in docs/RESULTS.md; brain/tests/test_results_md.py checks it) -->
## Where every number lives

[docs/RESULTS.md](docs/RESULTS.md) is generated by `scripts/results_summary.py` from committed result files, and CI fails when it
is stale. It keeps the [held-out and blind suites](docs/RESULTS.md#held-out-and-blind-suites-held-out--blind) apart from the
[grasp tests](docs/RESULTS.md#grasp-tests-dev), the [fetch runs](docs/RESULTS.md#fetch-runs-dev) and other development results.
<!-- results-linked:end -->

## How it was built and checked

- **Held-out and blind suites** are committed alone before their run, with the sha256 recorded; the assistant that built the
  system never opens them and reads only a brief with totals. After the first scored run a suite is spent and becomes a regression
  set. Frozen results are never re-scored.
- **Pre-registered decision rules** for every model swap, written before training. Six candidates failed their rules and were not
  adopted (list above).
- **Incident log** (`docs/incidents/incidents.jsonl`): every confirmed root cause gets a record in the same commit as the fix, with
  evidence quoted verbatim at a fixed commit (checked by a test); unconfirmed causes are marked partial.
- **Ground-truth scoring** in Gazebo; a claim the robot makes that ground truth contradicts is counted as a wrong claim.
- **Shared GPU lock** for every Gazebo / Docker / GPU batch on the shared laptop (`scripts/gpu_lock.sh`), plus a quiet gate and a
  guard that keeps the local LLM out of GPU memory outside the lock.

## Limits

- **Simulation only.** No real hardware; the cameras render clean, noise-free images.
- **Fetch is development-level:** small n (15, 6, 14 tries), no held-out fetch suite; mini cones and the mini toolbox fail more
  often than the can and the extinguisher.
- **VLN in Gazebo is modest** (16/25 in blind v3), with landmark positions from ground truth, not the robot's own map. Two Nav2
  detours through rooms outside the plan have no confirmed cause. Fixes made after each blind run are tested only on that suite.
- **The VLA does not fit the laptop's runtime budget** and grasped far less often than the scripted pipeline.
- **The VLM is a weak witness** (recall well below precision); it never adds facts on its own.
- **English only, regex-based safety rules**; the red-team suites are small and use one model.
- **Single runs** for several results (no variance); stop latency is about 1 s wall time; detector recall drops beyond 2-3 m.
- **The browser demo is a mock** with a keyword planner.

## Future work

- A held-out fetch suite and an end-to-end combined test.
- VLN with landmark positions from the robot's own map; recording the costmap to explain the Nav2 detours.
- A faster gait that passes the start gate (curriculum on starts from rest, then the held-out speed suite and the Gazebo check).
- A smaller / faster grasp policy (ACT or a distilled model) if a learned controller is still wanted; request logging for the
  VLA server timeouts (INC-20261203-17, open).
- Open-vocabulary perception; a real robot.

## How to run

**Needs:** Linux or WSL2, Docker with the NVIDIA runtime, a GPU with about 6 GB, 16 GB RAM.

```bash
docker compose build sim                              # ROS 2 Jazzy + Gazebo Harmonic image (MoveIt image: docker/ros-moveit)
# the LLM: Ollama on port 11435 with the gurdy-sft-400 model (scripts/lib_ollama.sh starts and checks it)

WORLD=lab4 scripts/start_web_robot.sh                 # robot + LLM agent + web app (prints a local URL and a private token)
GUI=true WORLD=lab4 scripts/start_web_robot.sh        # also open the Gazebo window
WORLD=lab4 scripts/start_web_robot.sh voice           # hold the mic button / Space to talk
FETCH=true scripts/start_web_robot.sh                 # arm + fetch ("bring me the blue can")

scripts/start_web.sh                                  # browser-only mock (no GPU, no Gazebo)

scripts/make_host_venv.sh && scripts/ci_local.sh      # tests without Docker (the same steps as GitHub Actions)
```

Keep the access token private. Phone and remote access: `docs/phase7_voice.md`, `docs/phase7_phone.md`, `docs/phase7_remote.md`.
Plan and status: [ROADMAP.md](ROADMAP.md). License: MIT.

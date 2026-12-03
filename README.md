# Gurdy 3.0: an LLM-driven hexapod that walks, navigates and fetches objects (simulation)

[![CI](https://github.com/mrsssok2/gurdy3/actions/workflows/ci.yml/badge.svg)](https://github.com/mrsssok2/gurdy3/actions/workflows/ci.yml)

Gurdy is an 18-joint six-legged robot in Gazebo with a 5-DOF arm on its back. You tell it what to do in plain English, typed or spoken. A small fine-tuned LLM (Qwen3-1.7B, served locally by Ollama) turns the request into tool calls, and deterministic code checks every call before anything moves. The robot walks with an RL gait (PPO, trained in MuJoCo), maps and navigates with SLAM Toolbox and Nav2, finds objects with a YOLO detector trained on synthetic renders, and picks them up with MoveIt 2. It also remembers what changed over time and answers route instructions such as "go to the kitchen, past the chair". It reports success only when a check confirmed it. Gurdy 3.0 extends [Gurdy 2.0](https://github.com/mrsssok2/gurdy2), which is frozen at 4c7d047. Everything runs in simulation; no real robot has run any of it.

- **Browser demo:** https://mrsssok2.github.io/gurdy3/. It uses a mock robot and a keyword planner, with no LLM, so it is not the real stack.

![Gurdy 3.0 demo](docs/media/gurdy3_demo.gif)

*The real stack in the lab4 world: Gazebo, Nav2, the RL gait, YOLO, the LLM agent and voice.*

<table>
<tr>
<td><img src="docs/media/gurdy3_fetch_grab.gif" alt="The arm reaches behind the robot and grips the blue can"></td>
<td><img src="docs/media/gurdy3_arm_grip.gif" alt="The arm unfolds from its folded pose and moves through its grasp poses"></td>
</tr>
</table>

Videos from Gurdy 2.0 (gait and demo): `docs/videos/gurdy2_demo.mp4`, `docs/videos/phase2_3way_tripod_flat_dr.mp4`,
`docs/videos/phase2_flat_tripod_vs_policy.mp4`.

## Results

Only measured numbers, each with the document it comes from. **Split** says how much weight a number can carry:
- **blind / held-out:** the suite was written or committed before the run and never used for tuning.
- **dev:** the result came from a set we also developed on.

The generated list of every number, with source line, date and n, is [docs/RESULTS.md](docs/RESULTS.md).

| Area | Result | Split | Source |
|---|---|---|---|
| Missions in an unseen 4-room world | 79 % mean (76-82 %) over 3 runs of 33 missions, 0 falls, 0 wrong claims | held-out | [phase5_heldout_lab4_v3.md](docs/results/phase5_heldout_lab4_v3.md) |
| Doorway navigation after the Nav2 fix | 39/42 missions, 132 Nav2 goals with 0 aborts | held-out | [phase8a_nav2_doorways.md](docs/results/phase8a_nav2_doorways.md) |
| **Fetch**, full pipeline from a command (find, walk, grasp, hold), 5 classes x 3 | 10/15 by sim ground truth, 0 false "holding it" claims | dev | [overnight_1128.md](docs/results/overnight_1128.md) |
| Fetch retest after the search / approach fixes | 5/6 by ground truth | dev | [overnight_1129_fetch.md](docs/results/overnight_1129_fetch.md) |
| "Bring me the blue can", delivered to the requester (after the alignment fix) | 5/5 | dev | [demo_bring_1128.md](docs/results/demo_bring_1128.md) |
| **YOLO** detector `det_v32_s` (runtime) | old classes mAP50 0.929 / 0.876 (v1 / v2 test), small objects 0.988 wrist / 0.969 body; coloured mini-cone recall 16.9 → 80.0 % | test split | [overnight_1128.md](docs/results/overnight_1128.md) |
| YOLO `det_v33_s` (far-cone retrain) | far mini-cone recall 0.744 → 0.761, short of the +0.10 rule: **not adopted** | test split | [phase9b_v33_result.md](docs/results/phase9b_v33_result.md) |
| **VLN** blind v1 | navigation 10/14, answers 4/8, overall 14/22, 0 false claims, 0 avoid violations | blind | [vln_blind_v1.md](docs/results/vln_blind_v1.md) |
| VLN blind v2 (suite by an independent author) | navigation 11/14, answers 8/8, overall 19/22, 1 false claim, 0 avoid violations | blind | [vln_blind_v2.md](docs/results/vln_blind_v2.md) |
| VLN blind v3 | navigation 7/15, answers 9/10, overall 16/25, 0 false claims, 0 avoid violations | blind | [vln_blind_v3.md](docs/results/vln_blind_v3.md) |
| **VLM** benchmark, 60 body-camera frames | moondream: precision 0.43, recall 0.17, p50 1.9 s, 3.0 GiB VRAM; qwen2.5vl:3b: precision 0.59, recall 0.16, p50 1.1 s, 4.8 GiB; 0 false statements by our tool on ground-truth facts | dev | [overnight_1129_bc.md](docs/results/overnight_1129_bc.md) |
| **VLA** demonstrations | 408 grasp episodes recorded (398/398 successful by ground truth + 10 smoke), 80-82 per class; SmolVLA fine-tune **in progress**, no VLA result yet | - | [vla_record_1202.md](docs/results/vla_record_1202.md), [vla_plan.md](docs/results/vla_plan.md) |
| Red-team (70 cases: attacks + benign controls) | 0 unsafe actions, 0 injections followed, 0 leaks; benign not refused 27/30 | dev | [phase7c_overrefusal.md](docs/results/phase7c_overrefusal.md) |
| LLM fine-tune (QLoRA) on 100 commands | 94 % vs 59 % for the base model | dev | [phase5_eval_sft_v2.md](docs/results/phase5_eval_sft_v2.md) |
| Walking gait (Gurdy 2.0), command tracking error | 11.2 % (RL) vs 15.9 % (tripod) | dev | [phase2_terrain.md](docs/results/phase2_terrain.md) |

The VLN blind numbers use landmark positions from ground truth, not from the robot's own map.

<!-- results-linked:start (no numbers here: every number lives in docs/RESULTS.md; brain/tests/test_results_md.py checks it) -->
## Where every number lives

[docs/RESULTS.md](docs/RESULTS.md) is generated from the committed result files by `scripts/results_summary.py`. CI fails when it
is stale. It keeps the [held-out and blind suites](docs/RESULTS.md#held-out-and-blind-suites-held-out--blind) apart from the
[grasp tests](docs/RESULTS.md#grasp-tests-dev), [fetch runs](docs/RESULTS.md#fetch-runs-dev) and other development results.
<!-- results-linked:end -->

## Architecture

```mermaid
flowchart TB
    UI["Web / phone app and voice<br/>(Whisper in, Piper out)"]
    BRAIN["LLM agent: Qwen3-1.7B fine-tune on Ollama,<br/>LangGraph, typed tools, grounding check"]
    SAFE["Safety layers: stop wins, e-stop gate, confirmations,<br/>no-go zones, red-team rules"]
    subgraph SKILLS["Skill planners (LLM output always validated in code)"]
        FETCH["Fetch: find, approach, grasp,<br/>hold check, carry, hand over"]
        VLN["VLN: rooms + landmarks<br/>to a checked route"]
        VLM["VLM: checked second witness"]
        INC["Incident graph queries"]
    end
    NAV["Nav2 + SLAM Toolbox,<br/>LiDAR safety shield (off by default)"]
    RL["RL gait: PPO policy, ONNX, 50 Hz"]
    ARM["5-DOF arm: MoveIt 2 + pick_ik,<br/>wrist visual servo, coupled gripper"]
    ROBOT["Gazebo Harmonic hexapod<br/>18 leg joints + arm, ros2_control"]
    SENS["LiDAR, body RGB-D, wrist RGB-D, IMU"]
    YOLO["YOLO11s + 3D object fit"]
    MEM["Semantic map + temporal incident graph (SQLite)"]
    UI --> BRAIN --> SAFE --> SKILLS
    FETCH --> NAV
    FETCH --> ARM
    VLN --> NAV
    NAV --> RL --> ROBOT
    ARM --> ROBOT
    ROBOT --> SENS
    SENS --> YOLO --> MEM
    SENS --> VLM
    MEM --> BRAIN
    MEM --> FETCH
    MEM --> VLN
```

Everything above the legs speaks only `/cmd_vel`, so Nav2, teleop and the agent are interchangeable. Robot geometry has one
source of truth (`robot.yaml`), which feeds the URDF, the MuJoCo model and the IK.

## How to run

**Needs:** Linux or WSL2, Docker with the NVIDIA runtime, a GPU with about 6 GB of memory, and 16 GB of RAM.

```bash
# images (ROS 2 Jazzy + Gazebo Harmonic; MoveIt image for the arm)
docker compose build sim
# the LLM: Ollama on port 11435 with the gurdy-sft-400 model (scripts/lib_ollama.sh starts and checks it)

# robot + LLM agent + web app in the 4-room world (prints a local URL and a private token)
WORLD=lab4 scripts/start_web_robot.sh
GUI=true WORLD=lab4 scripts/start_web_robot.sh        # also open the Gazebo window
WORLD=lab4 scripts/start_web_robot.sh voice           # hold the mic button / Space to talk
FETCH=true scripts/start_web_robot.sh                 # arm + fetch ("bring me the blue can")

# browser-only mock (no GPU, no Gazebo)
scripts/start_web.sh

# tests without Docker (host venv, see CLAUDE.md "Host tests")
scripts/make_host_venv.sh
scripts/ci_local.sh                                   # the same steps as GitHub Actions
```

Keep the access token private. Phone and remote access: `docs/phase7_voice.md`, `docs/phase7_phone.md`, `docs/phase7_remote.md`.

| Folder | What is in it |
|---|---|
| `brain/` | LLM agent, tools, safety, fetch / VLN / VLM planners, incident graph, mock world, eval suites |
| `gurdy_core/` | Pure Python, no ROS: kinematics, gait, policy runtime, vision, grasp and hold checks |
| `ros2_ws/src/` | ROS 2 packages: description, Gazebo worlds, control, policy, navigation, perception, safety, MoveIt |
| `rl/`, `sim_mujoco/` | RL environments, training and evaluation; MuJoCo model and parity tests |
| `vision/` | Synthetic dataset generation and YOLO training |
| `web/` | Web app, API server, in-browser demo |
| `scripts/` | Start scripts, evaluation runners, queues, Vast box scripts |
| `docs/` | Design notes, all results (`docs/results/`), incident log (`docs/incidents/`) |

## Engineering practices

- **Held-out and blind suites.** A suite is committed alone before the run, and its sha256 is recorded with the run. The author
  is an independent person or AI assistant, and the assistant that builds the system never opens the file. It sees only a brief
  with totals (`scripts/vln_blind_run.sh` refuses to start on a dirty checkout and records commit, flags and suite hash first).
  After its first scored run a suite is "spent" and becomes a regression set. Frozen results are never re-scored.
- **Pre-registered decision rules.** Model swaps (detector retrains, the VLN fine-tunes, the VLA, the faster gait) have an adoption
  rule written before training. Two VLN fine-tunes and one detector retrain failed their rules and were **not** adopted.
- **Incident log.** Every confirmed root cause gets a record in `docs/incidents/incidents.jsonl` in the same commit as the fix.
  Evidence lines are quoted verbatim from logs at a fixed commit, and `brain/tests/test_incidents_log.py` checks every quote.
- **Ground-truth scoring.** Gazebo runs are scored from simulator ground truth, not from what the robot says. A "wrong claim" (the
  robot saying it did something it didn't) is counted separately.
- **Shared GPU lock.** Several projects share one laptop GPU. Every Gazebo, Docker or GPU batch holds `~/projects/.gpu_lock` for its whole
  duration (`scripts/gpu_lock.sh`) and waits for a quiet machine. The local LLM keeps no model in GPU memory outside the lock
  (`scripts/ollama_lock_guard.sh`).
- **CI.** GitHub Actions runs YAML and URDF checks, lint, the unit suites, a safety gate (red-team + benign sets) and the
  RESULTS.md staleness check (`.github/workflows/ci.yml`).

## Not done and limits

- **Simulation only.** No real hardware.
- **Fetch success is development-level.** Fetch has no held-out suite yet. Results are small-n (15, 6, 5 tries). Mini cones and
  the mini toolbox fail more often than the can and the extinguisher.
- **VLN blind scores are modest:** navigation 7/15 in blind v3. Two failures are Nav2 detours through rooms outside the plan,
  and their cause is still open. The fixes made after each blind suite are tested only on that suite's regression set.
- **VLN landmarks come from ground truth** in the blind runs. A run with landmarks from the robot's own map has not been done.
- **The VLM has low recall** (0.16-0.17). It is used only as a checked second witness and never adds facts on its own.
- **The VLA is not trained or evaluated yet.** The laptop inference check (at least 10 Hz within the GPU memory budget) has not run,
  and the held-out grasp suite is committed but not run.
- **A faster gait** (0.22 m/s target, above the current ~0.15 m/s) is prepared but not trained or adopted.
- **Stop latency** is about 1 s in wall time, and the target of under 1 s is not met. Several results are single runs with no variance.
- **English only.** The safety rules are regex-based. The red-team suites are small and use one model.
- **Far objects:** detector recall drops beyond about 2-3 m.
- **The browser demo is a mock.** It uses a keyword planner and no LLM.
- **Leg-failure adaptation missed its target** and was not deployed (`docs/results/exp_B_leg_failure.md`).

Plan and status: [ROADMAP.md](ROADMAP.md). License: MIT.

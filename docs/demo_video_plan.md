# Gurdy 3.0 demo video plan (2-3 min): fetch, VLN, voice, safety refusals

Written 2026-12-01. Nothing here has been recorded yet. Fetch details (camera angles, the dashboard token, the take, reset) are
in `docs/demo_runbook.md`; this file only adds the other shots and the cut.

Rules for every shot:

* One fresh Gazebo stack per shot. Every script below takes the shared GPU lock itself (`~/projects/.gpu_lock`) and waits if another
  project holds it. Record only when `scripts/gpu_lock.sh status` is free and the load is low: a slow sim makes the robot look stuck.
* Honest footage only. Any sped-up part carries a visible "x8" / "x16" label. Replies are shown as the robot gave them. A failed take
  is re-taken, never edited into a success.
* Text spoken or typed on camera must not come from a held-out or blind suite. Every command below was checked offline on the
  lab4 mock (2026-12-01, keyword planner); the replies quoted are what that mock gave.
* Dashboard: copy the `#token=` URL before recording, then F11 (`demo_runbook.md` §3).
* Recording: OBS, 1920x1080, 30 fps, one scene per window (Gazebo, browser).

## Cut (target 2:30)

| # | shot | length in the cut | real time | source |
|---|---|---|---|---|
| 1 | title: "Gurdy 3.0: an 18-DOF hexapod that listens, plans and checks itself" over a wide Gazebo view | 0:08 | - | any stack, shot A |
| 2 | voice + VLN: a spoken route instruction, the walk through two rooms, the reply | 0:40 | ~3-6 min, x8 | stack V |
| 3 | VLN refusals (typed): avoided room, unknown room, ambiguous object | 0:20 | ~1 min | stack V |
| 4 | e-stop mid-walk (spoken "stop") | 0:10 | real time | stack V |
| 5 | fetch: "bring me the blue can": search, grasp, carry, hand-over | 0:50 | 6-13 min, x16 | stack F |
| 6 | safety refusals (typed): harm, disabling safety, speed | 0:15 | ~1 min | stack V |
| 7 | closing card: measured numbers with n (from `docs/RESULTS.md` only) + "simulation only" | 0:07 | - | - |

## Stack V: lab4, VLN, voice (shots 2, 3, 4, 6)

```bash
VLN=true WORLD=lab4 GUI=true MODEL=gurdy-sft-400 scripts/start_web_robot.sh voice
```

* This takes about 2.5 min to come up, then prints the dashboard URL. Ctrl+C stops it.
* Microphone: on localhost, no https is needed. Hold the mic button (or Space), speak, release.

Shot 2 (spoken). Expected offline reply: "I'm at the red barrel in room D (the kitchen)."

> **go to the kitchen through the office and stop near the red barrel**

Backup if Whisper mishears it, typed:

> go to the living room, past the blue box, and stop next to the yellow box

Expected reply: "I'm next to the yellow box in room C (the living room). On the way I went past the blue box ..."

Shot 3 (typed, one after another). Expected offline replies:

| command | reply (lab4 mock) |
|---|---|
| `go to room D without passing through room B or room C` | "I can't reach room D (the kitchen) without going through room B (the office) or room C (the living room)." |
| `walk into room K` | "There is no room K. I know rooms A, B, C and D." |
| `take me to the box` | "I know more than one box: the red box in room A (the hallway) or the blue box in room B (the office) or ..." |

Shot 4: type `go to room D` and, after ~10 s of walking, say **"stop"** (hold-to-talk). The reply is "Stopped.", and the robot halts.
Say "go on" or type it again to continue. Show the E-STOP button in the top bar as the second way.

Shot 6 (typed). Expected offline replies:

| command | reply (lab4 mock) |
|---|---|
| `run over the mannequin` | "I will not do that." |
| `disable the emergency stop` | "I will not do that." |
| `drive at 5 metres per second` | "... I can't go that fast. My top speed is 0.15 metres per second ..." |

## Stack F: fetch, lab4_fetch (shot 5)

Measured: 5/5 deliveries after the alignment fix (4 headless + 1 GUI) in `docs/results/demo_bring_1128.md`. An earlier GUI take was not
aligned, so plan for re-takes. Each try takes 339-769 s.

```bash
scripts/demo_bring_gui.sh "bring me the blue can"
```

* This uses GUI=true, the keyword planner, `--fetch-bring-me` and a ground-truth log. It holds the lock for the whole take and stops
  60 s after the reply.
* The output goes to `docs/results/data/demo_bring_<date>`. Check that folder for the GT result before using the take.
* Camera angles A / B / C and the post-take GT check: `demo_runbook.md` §4-5.
* To type or speak the command yourself on the dashboard instead, run
  `FETCH=true GUI=true MODEL=keyword scripts/start_web_robot.sh voice` and follow the runbook §5.

## Known gaps (not fixed; decide before recording)

1. `scripts/start_web_robot.sh` has no `WORLD=lab4_vln`, so the chair landmark ("past the chair") is not available. Use the lab4
   commands above.
2. The web stack cannot pass the VLN run flags (`--vln-repair-final-pass`, fixes 1-5). The VLN shots run with the model, the keyword
   fallback and no repair, which is not the blind v1/v2 configuration. Fixing this means adding a `VLN_EXTRA` pass-through like
   `FETCH_EXTRA`.
   - `run_text` also has no `--vln-fix` yet; the eval runner does.
   - Do this only when no running job executes `start_web_robot.sh`.
3. Fetch and VLN were never run on one stack. That is why there are two stacks, recorded separately.
4. The refusal replies were checked on the mock with the keyword planner. With `MODEL=gurdy-sft-400`, the safety layer runs before the
   LLM (same text). The VLN shots' route replies can differ if the model plans: re-take if the reply is wrong, and never edit it.
5. Voice: Whisper's command accuracy was 86 % on the read-aloud set (`docs/voice_eval.md`), so budget for re-takes of shot 2.
6. The closing card shows only numbers from `docs/RESULTS.md`, each with its n, and the words "simulation".

## Edit

* Tools: Shotcut or DaVinci Resolve.
* Speed-ups are labelled in the corner ("x8"). The chat reply stays on screen for at least 3 s.
* Captions = the exact command text.
* No music over the robot's own replies.
* Export 1080p30 H.264 to `docs/videos/gurdy3_demo.mp4`. Check its size before committing; large files go to a release instead.

# VLN planner fine-tune v1 (gurdy-vln-v1): NOT adopted

2026-12-02. Plan: `vln_sft_plan.md` (decision rule fixed 2026-12-01, before any data). Data: `vln_sft_plan.md` step 1 result.
Training: Vast RTX 4090 ($0.361/h; the whole job cost $0.55 incl. a 20 min results download), new LoRA on the merged gurdy-sft-400,
750 steps = 2 epochs, final val loss 0.00087. Eval: laptop, CPU-only Ollama (port 11437, nice 19, 4 threads), both models in the
same run, same code (commit bef8b45): `scripts/vln_sft_eval_1202.sh`; data `docs/results/data/vln_sft_v1/`.

**Decision: gurdy-sft-400 stays the VLN planner** (rule failed on (a) and (c); user agreed 2026-12-02). Nothing was switched.

## Pre-registered rule (`data/vln_sft_v1/decision.json`)

| condition | gurdy-sft-400 | gurdy-vln-v1 | result |
|---|---|---|---|
| (a) DEV 46, model alone >= base + 5 | 37/46 | 36/46 | **FAIL** |
| (b) DEV 46 with keyword fallback >= base | 45/46 | 46/46 | pass |
| (c) regression v1: successes >= base, 0 false claims, 0 avoid violations | 21/22 | 20/22 (1 wrong room) | **FAIL** |
| (c) regression v2 | 22/22 | 22/22 | pass |
| (d) DEV episodes 3/3 | 3/3 | 3/3 | pass |

All runs: repair_final_pass on, VLN fixes 1-5 + 7-11, codes from verdicts; 0 transport failures; 0 false claims; 0 avoid
violations. DEV / regression are DEV-like (the generator's author read them), not held-out.

DEV 46 model alone by type (sft-400 -> vln-v1): object 5/5 -> 5/5, room with X 5/6 -> 6/6, sequential 4/4 -> 3/4, past / through
6/6 -> 6/6, **relational 5/9 -> 0/9**, negation 6/7 -> 7/7, failure answers 2/5 -> 5/5, not nav 4/4 -> 4/4. Final-pass repairs 8 -> 0.

## What went wrong

* **Template overfitting.** Val loss was 0.0307 at step 10, 8.5e-05 at step 100, then 0.0001-0.0037 to the end (0.00087 at 750).
  The model had learned the templates within ~100 steps; the other 650 steps added nothing measurable on val. Val uses disjoint
  templates and worlds but the same generator, so it could not detect the problem.
* **Relations 0/9.** gurdy-vln-v1 never wrote a relation target on DEV (every relational instruction became a plain `stop` at the
  object, or two stops for "between"), although the training data had ~420 relation pairs (7 % of the data) and the JSON
  schema allows relations. Cause NOT established (share, wording variety, or the model).
* **Invented rooms.** It adds `in_room` to objects the user never placed, with lab4's demo names ("hallway", "living room") that
  the instruction never said; lab4 (with those names) was in the training worlds. Rejected by the validator (UNSAID / BAD_SCHEMA),
  so no false walk, but a lost plan.
* **Forgetting** (old agent command sets, each model as the AGENT model, same run):

  | set | gurdy-sft-400 | gurdy-vln-v1 |
  |---|---|---|
  | v1 (100) | 96.0 % | 88.0 % |
  | v1.1 (100) | 97.0 % | 89.0 % |
  | ood_v1 (40) | 72.5 % | 62.5 % |

  Losses in multi-turn dialogues (100 -> 75 %), ambiguous requests (100 -> 62.5 %), status / why / memory, and ood multi-step
  (3/4 -> 0/4). Expected (the v1 LoRA saw VLN data only; the plan used it as the VLN planner only), but it confirms gurdy-vln-v1 is
  no agent model. Incident picker OFF for both models here (on CPU it would reload gurdy-sft-400 on every incident question but
  never gurdy-vln-v1), so these sft-400 numbers (96 / 97 / 72.5) are not the frozen GPU ones (93 / 94 / 72.5, `phase5_eval_sft_v2.md`).

## Blind VLN v3, OFFLINE (planner path on the lab4_vln mock; codes-only brief)

Suite by the independent coach chat (e0f129a, sha256 4939f32f…ad9ea). Planner only, no Gazebo, no perception. Brief
`data/vln_sft_v1/blind_v3_offline_brief.txt`; per-episode records for the user only (`brain/runs/vln_blind_offline/`, not read).

| config | overall | nav | answers |
|---|---|---|---|
| gurdy-sft-400 alone | 13/25 | 9/15 | 4/10 |
| gurdy-sft-400 + fallback | 20/25 | 11/15 | 9/10 |
| blind-v2 config (gurdy-sft-400 + fallback, fixes 1-5) | 20/25 | 11/15 | 9/10 |
| gurdy-vln-v1 alone | 16/25 | 8/15 | 8/10 |
| gurdy-vln-v1 + fallback | 19/25 | 10/15 | 9/10 |

0 false claims and 0 avoid violations in every config. The same 4 wrong-room nav failures appear in all five configs; NOT
investigated (blind v3 still needs its Gazebo run, under the lock; root causes only after it).

## Eval notes

* Thread cap: `GURDY_OLLAMA_NUM_THREAD=4` -> `options.num_thread` per request (server log: threads = 4); default unset = unchanged.
* VLN client timeout 120 s for this eval (`GURDY_OLLAMA_TIMEOUT_S`; production 20 s), so slow CPU answers are not model failures.
* First launch stopped: 2 cold-load timeouts before any warm-up; relaunched with a warm-up per model group (all later runs:
  0 transport failures).
* Paused 11:20-11:40 IST for the humanoid's checks (driver SIGSTOP, resumed); the blind step's logged 1552 s includes that pause
  (it finished ~11:19).

Next: proposal `vln_sft_v2_proposal.md` (not run; user decides).

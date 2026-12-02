# VLN planner fine-tune v2 (gurdy-vln-v2): NOT adopted by the pre-registered rule

2026-12-02. Proposal: `vln_sft_v2_proposal.md`. Data: `brain/data_gen/vln_pairs_v2.py` (gen_meta + sha256 in `data/vln_sft_v2/`).
Pack sha256 931d6bd9…a401, results tar sha256 830a51b8…6e17 (same on box and laptop).

Training ran on a Vast RTX 4090; the box is destroyed:
- A new LoRA on the merged gurdy-sft-400, lr 1e-4, max-len 3328, at most 1 epoch.
- **Early stop at step 350 of 537. The best val loss was 0.007376 at step 200.** That checkpoint was merged and exported as GGUF
  Q4_K_M (1.05 GB).
- Validation loss (400 rows, VLN + agent mixed):

  | step | 50 | 100 | 150 | 200 | 250 | 300 | 350 |
  |---|---|---|---|---|---|---|---|
  | val loss | 0.00999 | 0.00950 | 0.01099 | **0.00738** | 0.01226 | 0.01118 | 0.01084 |

The eval ran on the laptop: CPU-only Ollama (port 11437, nice 19, 4 threads, 120 s client timeout), with both models in the same
run on the same code (commit 453722a). Driver: `VERSION=v2 scripts/vln_sft_eval_1202.sh`. It ran 18:00-19:07 IST, partly while the
humanoid project's CPU evals were running (load average up to ~6), so **all latency numbers below were measured under load**.

**Decision: gurdy-sft-400 stays.** The rule fails (a) and (c). Nothing was switched.

## Pre-registered rule (`data/vln_sft_v2/decision.json`)

| condition | gurdy-sft-400 | gurdy-vln-v2 | result |
|---|---|---|---|
| (a) DEV 46, model alone >= base + 5 | 37/46 | 36/46 | **FAIL** |
| (b) DEV 46 with keyword fallback >= base | 45/46 | 45/46 | pass |
| (c) regression v1: successes >= base, 0 false claims, 0 avoid violations | 21/22 | 20/22 (wrong-room rate 0.07) | **FAIL** |
| (c) regression v2 | 22/22 | 22/22 | pass |
| (d) DEV episodes 3/3 | 3/3 | 3/3 | pass |

Across all runs: 0 false claims, 0 avoid violations and 0 transport failures. DEV and regression are DEV-like, not held-out.

## DEV 46, model alone, by instruction type

| type | gurdy-sft-400 | gurdy-vln-v1 (earlier run) | gurdy-vln-v2 |
|---|---|---|---|
| object goal | 5/5 | 5/5 | 5/5 |
| room with X | 5/6 | 6/6 | 6/6 |
| sequential | 4/4 | 3/4 | **2/4** |
| past / through | 6/6 | 6/6 | 6/6 |
| relational | 5/9 | 0/9 | **1/9** |
| negation | 6/7 | 7/7 | 7/7 |
| failure answers | 2/5 | 5/5 | 5/5 |
| not nav | 4/4 | 4/4 | 4/4 |

DEV p50 latency per plan (under load): sft-400 2.1 s, vln-v2 3.6 s.

**Relations stay broken.** UPDATE (same day, `vln_relation_probe.md`, INC-20261202-03): the cause is the production JSON schema, not the training: without it vln-v2 writes the right relation 8/9 on DEV. v2 trained on 660 relation pairs (16 % of walks, 54 wordings) and still produced 1/9. The likely
causes v2 addressed (share, wording) are therefore not enough on their own. The cause is still not established.

## Forgetting is fixed: old agent command sets (each model as the AGENT model, incident picker off for both)

| set | gurdy-sft-400 | gurdy-vln-v1 (earlier run) | gurdy-vln-v2 |
|---|---|---|---|
| v1 (100) | 96.0 % | 88.0 % | **97.0 %** |
| v1.1 (100) | 97.0 % | 89.0 % | **98.0 %** |
| ood_v1 (40) | 72.5 % | 62.5 % | 70.0 % |

Mixing in the agent data worked: vln-v2 is within ±1 case on v1 / v1.1 and 1 case lower on ood_v1.

## Blind VLN v3, OFFLINE (planner path on the lab4_vln mock; codes-only brief `data/vln_sft_v2/blind_v3_offline_brief.txt`)

| config | overall | nav | answers |
|---|---|---|---|
| gurdy-sft-400 alone | 13/25 | 9/15 | 4/10 |
| gurdy-sft-400 + fallback | 20/25 | 11/15 | 9/10 |
| blind-v2 config | 20/25 | 11/15 | 9/10 |
| gurdy-vln-v2 alone | 17/25 | 8/15 | 9/10 |
| gurdy-vln-v2 + fallback | 19/25 | 10/15 | 9/10 |

0 false claims and 0 avoid violations in every config. The sft-400 rows are identical to the v1 run. The same 4 wrong-room nav
failures appear in all configs. They are NOT investigated: blind v3 still needs its Gazebo run, and root causes come only after it.

## Summary

v2 fixed forgetting (97 / 98 / 70 % vs v1's 88 / 89 / 62.5 %). Fewer of its plans are rejected on blind v3 (4 vs sft-400's 8), so it
leans less on the fallback. It did not fix relations (1/9). On the pre-registered metrics it is not better than gurdy-sft-400 (DEV 36 vs 37, regression v1 20 vs 21).
**A third fine-tune of the same kind is not recommended without first finding why relations fail** (for example, check whether
the base model writes a relation target at all when given the exact training prompt of a relation pair).

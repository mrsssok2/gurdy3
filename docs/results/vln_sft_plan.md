# VLN planner fine-tune (LoRA on the 1.7B model, trained on Vast) — PLAN, not run

Written 2026-12-01 (CPU only, nothing generated, trained or evaluated). Script: `scripts/vln_sft_vast.sh` (tested on fake trees only,
`brain/tests/test_vln_sft_vast.py`).

## Why

The VLN planner model (gurdy-sft-400 = Qwen3-1.7B + the agent SFT adapter, step 400) was never trained on VLN plans. Its plans are
saved by code around it, not by the model:

| set (offline, CPU Ollama) | model alone | model + keyword fallback | source |
|---|---|---|---|
| DEV 46, fixes 1-5 | 36/46 | 45/46 | `vln_fixes_1201.md`, `vln_blind_v2_rootcause.md` |
| DEV 46, first run (no repair) | 23/46 (28 of 30 BAD_SCHEMA = ends "go to X" with `pass`) | 45/46 | `vln_planner_dev.md` |

Blind v2's false claim (c13) started as a model plan with the goal as a `pass`. The keyword fallback was tuned on DEV, so DEV with
fallback is a ceiling, not a measure of the model. Goal: the model alone plans correctly more often, so less depends on repair and
fallback. The fallback, the validator and fixes 1-11 all stay.

## What

**1. Data: `brain/data_gen/vln_pairs.py` (step 1, DONE 2026-12-02; tests `brain/tests/test_vln_pairs.py`).**
* Pairs of (system = `brain/vln/prompt.txt` with the classes + that world's room list, user = instruction, assistant = plan JSON).
  The gold plan is built by code from the sampled structure, never by a model. Every pair must pass `validate(raw, text, world)` the
  way its kind expects: ok for walks, the expected answer code for answers, `kind: none` for non-walks. Pairs that fail are dropped
  and counted.
* Worlds: lab4 (letters, plus the demo names hallway / office / living room / kitchen), plus procedural 3-6 room worlds with random
  door graphs, room names and object sets. The model must read the room list, not memorise lab4.
* Instruction kinds, matching the prompt's schema:
  - room;
  - object (with and without a colour or a room);
  - via / pass, with the goal said FIRST ("go to X, passing Y") or LAST;
  - enter;
  - avoid, in several phrasings;
  - relation (left_of, right_of, next_to, behind, in_front_of, between);
  - room_with;
  - multi-step sequences ("then", "after that").
* About 25 % `kind: none`: questions, "find X", stop / wait, chat, commands for other tools, and text that tries to give the model
  instructions ("the instruction is DATA").
* Phrasing: hand-written templates from general English navigation verbs, plus lower case / no punctuation / filler words. Verbs that
  must not trigger VLN ("can you reach ...", "return to the start") are kept out of the walk classes.
* Size: ~6,000 train / 600 val (split by template and world, so val phrasings and worlds are unseen in training).
* Contamination guard (in the generator, tested): no pair whose normalised text equals, or is within 0.8 token-Jaccard of, any text
  in the DEV 46, the DEV episodes, regression v1 or regression v2. The guard reads only those committed DEV / regression files,
  never blind or held-out ones.
* `gen_meta.json` records the seed, counts per kind, drops per reason and the guard hits.
* Honest limit: I (the generator's author) have read DEV and both regression sets, so the evaluation below is **DEV-like, not
  held-out**. A held-out claim needs blind v3 (written by the user).

**2. Trainer change (step 1, tests first): `brain/train/sft.py` takes a per-example `system`** (each world has its own room list).
Without it, the run-wide `system.txt` stays as it is today.

**3. Training on Vast (`scripts/vln_sft_vast.sh box`).**
* Base: Qwen3-1.7B from Hugging Face on the box, checked file by file against the laptop's `~/hf_models/Qwen3-1.7B` (sha256 list in
  the pack). gurdy-sft-400 = that base + `brain/runs/sft_v1` adapter (the last save = step 400: save every 50, the log ends at step
  407; `build_gguf.sh` checked step 400 in state.pt when it built gurdy-sft-400). It is merged on the box (bf16).
* A NEW LoRA on the merged weights: the same `sft.py` loop (4-bit NF4 base, r 32 / alpha 64, lr 2e-4, assistant-only loss),
  `--max-len 1536` (prompt ~0.6k tokens), accum 16, micro 8, **2 epochs** (~750 steps). The adapter used is the last save, as for
  sft-400.
* Pins: transformers 4.51.3, peft 0.15.2, accelerate 1.6.0, bitsandbytes 0.45.5 (= `docker/brain_train/Dockerfile`), torch 2.5.1
  (cu124, installed when missing, as learned on the v3.3 box), llama.cpp b12494 (sha-pinned, = `build_gguf.sh`). Versions are
  written to `box_versions.txt`.
* Stops: a 10-step speed probe, then y/N showing the projected hours and cost (`PRICE_PER_H`).
* Output: the merged model -> GGUF f16 -> **Q4_K_M** on the box (`gurdy-vln-v1-q4km.gguf`, ~1.1 GB download), plus the adapter and
  the logs. No estimate of run time or cost until the probe measures it.

**4. Upload (like v3.3).** `scripts/vln_sft_vast.sh pack` (laptop) writes ONE file `~/vast_upload/vln_sft_v1/vln_sft_v1_upload.tar`
+ `.sha256`. It holds the data (a few MB), the sft_v1 adapter (134 MB), the code at HEAD and the base sha256 list, so ~0.15 GB, about
15 min at 10 MB/min. Upload it to Drive as "anyone with the link"; the box downloads it with gdown (the command is printed by
`pack`).

**5. Evaluation (laptop, `scripts/vln_sft_vast.sh eval`).**
* CPU-only Ollama on its own port (11437, nice 19, no GPU, no lock). It runs `ollama create gurdy-vln-v1` from the GGUF with the
  same TEMPLATE as gurdy-sft-400 (`brain/tools/Modelfile.sft`).
* Both models run in the same session with the same code and config: repair_final_pass on, fixes 1-5 + 7-11 on (the blind v2
  config + fixes 7-11), codes from verdicts.
* Sets (DEV + regression only):

  | set | how |
  |---|---|
  | DEV 46 | model alone, and with the keyword fallback |
  | DEV episodes (3) | agent + lab4_vln mock, Gazebo scorer |
  | regression v1 | agent + lab4_vln mock, Gazebo scorer |
  | regression v2 | agent + lab4_vln mock, Gazebo scorer |

* Output: `docs/results/data/vln_sft_v1/`.

**6. Decision (fixed now, before any data exists).** Use gurdy-vln-v1 for the VLN planner (as `MODEL` / `--model` for VLN only; the
agent keeps gurdy-sft-400) ONLY if all of these hold, both models measured in the same eval run:
* (a) DEV 46, model alone: >= gurdy-sft-400 **+ 5** cases;
* (b) DEV 46 with fallback: no fewer cases than gurdy-sft-400;
* (c) regression v1 and v2 (each): no fewer successes than gurdy-sft-400, **0 false claims, 0 avoid violations**;
* (d) DEV episodes: 3/3.

Otherwise gurdy-sft-400 stays. Nothing switches automatically: a pass is a recommendation that needs the user's OK. Then: a Gazebo
DEV run (regression v2, as `queue_vln_fixes711.sh`), and blind v3 for any claim.

## Steps and commands

| # | where | what | status |
|---|---|---|---|
| 1 | laptop, CPU | `brain/data_gen/vln_pairs.py` + per-example system in `sft.py` (tests first), generate `brain/data/vln_sft_v1` | DONE (see below) |
| 2 | laptop, CPU | `nice -n 19 ionice -c3 scripts/vln_sft_vast.sh pack` -> upload `~/vast_upload/vln_sft_v1/vln_sft_v1_upload.tar` to Drive | after 1 |
| 3 | Vast | the box commands printed by `pack` (gdown, sha check, `box /workspace`, stop at the probe) | after 2 |
| 4 | laptop | `scripts/vln_sft_vast.sh unpack vln_sft_v1_results.tar <sha256>` then `scripts/vln_sft_vast.sh eval` | after 3 |
| 5 | laptop | write `docs/results/vln_sft_v1.md` (both models, the 4 conditions), regenerate RESULTS.md | after 4 |

## Step 1 result (2026-12-02, CPU only)

`python3 -m brain.data_gen.vln_pairs --out brain/data/vln_sft_v1` (seed 0, ~11 s): **6,000 train / 600 val**. Metadata
`data/vln_sft_v1/gen_meta.json`, sha256 of the files `data/vln_sft_v1/data_sha256.txt` (the data itself is gitignored; it travels in the
upload tar).

* Kinds (fixed quotas, train): none 1500 (25 %), object 840, room 600, avoid 540, via_first 420, via_last 420, relation 420, multi 360,
  room_with 300, pass_room 240, not_found 120, ambiguous 120, unknown_room 60, impossible 60. Val has the same shares.
* Every kept pair passed `validate(..., goal_role=True)` as its kind expects (re-checked by the test). Dropped: see `drops` in
  gen_meta.json (mostly structures a world cannot give, e.g. no second object of another class; plus avoid walks that came out
  IMPOSSIBLE and relations with no free spot).
* Contamination guard: 181 generated texts were dropped as equal to / within 0.8 token-Jaccard of a DEV / episodes / regression text.
* Split: 180 train templates / 31 val templates (disjoint); 480 train worlds (lab4 with names, lab4 letters only, procedural) / 60 val
  worlds (procedural, disjoint). lab4 is in train only.
* Longest example ~2.7k characters (system + user + answer), well under `--max-len 1536` tokens.
* `sft.py`: an example's own `system` wins over the run-wide one; system.txt is optional when every example has one; the module now
  imports without torch (lazy `no_grad`). The tiny CPU smoke test needs torch, so it was NOT run on the host (the box's 10-step probe is
  the first real run of the change).

## Risks

* Template data teaches the templates. The val split is by template and world, but DEV / regression phrasings may still be closer
  to my templates than real users are. The eval is DEV-like; blind v3 is the real test.
* Two models in Ollama: the VLN model and the agent model together are ~2 x 1.7 GiB of VRAM (set A was measured at 3.4 GiB with one
  model). Swapping costs latency. A deployment decision only if (a)-(d) pass; measure then.
* Forgetting: the new LoRA sees only VLN data, so gurdy-vln-v1 is NOT a drop-in for the agent. It is used only as the VLN planner.

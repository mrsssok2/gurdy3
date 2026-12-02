# VLN planner fine-tune v2 — PROPOSAL (no data generated, nothing trained)

Written 2026-12-02 after gurdy-vln-v1 failed the pre-registered rule (`vln_sft_v1.md`). The user decides whether it runs on Vast.
gurdy-sft-400 stays the VLN planner until a v2 passes the same rule **and** the user agrees.

## What went wrong in v1 (from `vln_sft_v1.md`)

| problem | evidence | v2 change |
|---|---|---|
| Template overfitting | val loss 0.0031 at step 10, ~0.0001 by step 100; 750 steps trained anyway. Val (disjoint templates, same generator) cannot tell steps apart | 1, 2 |
| Relations never produced | DEV 46 relational 0/9 alone (sft-400 5/9); ~420 relation pairs in training | 4 |
| Invented rooms | `in_room: "hallway"` / `"living room"` added to objects the user never placed in a room (lab4 demo names; lab4 was in train) | 3 |
| Forgetting risk | the v1 LoRA saw VLN data only (plan risk "not a drop-in for the agent") | 2 |

Cause of the 0/9 relations is NOT established (data share 7 %, phrasing, or the trained model itself). v2 addresses the likely ones; it
does not prove which one it was.

## Changes

1. **Early stop and checkpoint choice.** Save + evaluate every 25 steps; stop when the *mixed* val loss (VLN val + agent val,
   below) has not improved for 4 evaluations; keep the best checkpoint (not the last). Cap: 1 epoch. Lower lr 1e-4 (v1 2e-4).
   Honest limit: v1's VLN val loss was flat near zero after ~100 steps, so val loss alone may not separate checkpoints. Extra
   signal (cheap, CPU on the laptop, after the box): the generated **val_hard** set (new templates written separately from the
   train templates, relation-heavy, procedural worlds only) on the 3 best-by-loss checkpoints. Never DEV / regression / blind.
2. **Mix in the original SFT data** (`brain/data/full`, the data of gurdy-sft-400): replay ~30 % of the examples (~2,600 of
   8,400 agent examples, all families, stratified). They keep their run-wide agent system prompt (sft.py: per-example `system`
   wins, else system.txt). Agent val (`brain/data/full/val.jsonl`, 420) joins the stop criterion, so forgetting shows in the
   loss. max_len 1536 -> 3,200 (agent prompts ~2.4k tokens + answer).
3. **No lab4 in training.** Procedural worlds only, room names drawn at random from a bigger pool (letters, ~150 names, and
   2-3 word names), 3-8 rooms, random layouts and object sets. Room words only from that world's room list; the gold plan puts
   `in_room` ONLY when the instruction names the room (already true in v1 gold; v2 adds a test that the generator never emits it
   otherwise, plus extra pairs where the same object class sits in several rooms and the instruction names none ->
   AMBIGUOUS / no `in_room`).
4. **Relations: more wordings, larger share.** Relation share 7 % -> ~15 % of walks; ~3x more relation templates (left / right
   / beside / next to / by / near-side, behind / at the back of / on the far side of, in front of / facing / before, between /
   in the middle of / halfway between), word order varied ("left of X stop", "X, on its left side"), with and without colour /
   room. Same contamination guard (DEV / episodes / regression v1+v2, never blind).

Unchanged: generator design (gold by code, every pair validated as its kind expects), guard, train/val split by template and
world, LoRA r 32 / alpha 64 on the merged gurdy-sft-400 base, `scripts/vln_sft_vast.sh` flow (pack -> box -> unpack -> eval), the
decision rule of `vln_sft_plan.md` section 6 unchanged, plus the agent sets (v1 / v1.1 / ood_v1) and blind v3 offline as in v1.

## Estimated cost (estimate, not measured; the box's 10-step probe measures before the y/N)

| item | v1 measured | v2 estimate |
|---|---|---|
| tokens per epoch | 6,000 x ~710 = 4.3 M | 6,000 VLN x ~720 + 2,600 agent x ~2,900 = ~11.9 M |
| throughput (RTX 4090) | 2,536 tok/s | 2,000-2,500 tok/s (longer sequences) |
| training | 750 steps, 56 min (2 epochs) | <= 1 epoch: 1.3-1.7 h; early stop likely earlier |
| setup, merge, GGUF, results download | whole job incl. the 20 min results download: **$0.55 at $0.361/h = ~1.5 h** (user) | same steps; the download shrinks to ~2 min with the Drive upload below |
| **box total** | ~1.5 h, $0.55 | **~1.6-2.3 h** at <= 1 epoch (~1.2-1.5 h if early stop ends at about half an epoch) |
| **cost at $0.361/h** (RTX 4090, v1's measured price; Vast prices move) | $0.55 | **~$0.58-0.83**, ~$0.45-0.55 with an early stop at half an epoch |

## Results straight to Google Drive (rclone; simple, proposed for v2)

v1 kept the box running ~20 min ($0.12) while the results tar (~1.2 GB) was downloaded in the browser. Instead, the box uploads it
to Drive itself (datacenter upload, ~1-3 min) and can be destroyed right away; the laptop fetches it from Drive whenever convenient
(sha256 checked by `unpack` as now).

* Sign-in once, token only in an environment variable: on the laptop `rclone authorize "drive"` (browser sign-in, prints a token
  JSON); on the box `read -rs RCLONE_CONFIG_GDRIVE_TOKEN && export RCLONE_CONFIG_GDRIVE_TOKEN RCLONE_CONFIG_GDRIVE_TYPE=drive`
  (pasted, not echoed, not in shell history). rclone builds the remote `gdrive:` from these variables; no `rclone.conf`, no token in
  any file, script, log or commit. Prefer the `drive.file` scope (rclone sees only files it created; exact authorize flag to be
  checked against the rclone docs when implemented) and revoke the access in the Google account after the job.
* `scripts/vln_sft_vast.sh box`: after the results tar + sha256, if `RCLONE_CONFIG_GDRIVE_TOKEN` is set, `rclone copy` both to
  `gdrive:gurdy_vast/<name>/` and print the remote path; else the current behaviour (manual download). The script never echoes the
  variable (`set +x` around it; a test checks the script never writes it to a file). rclone pinned by version + sha256 like llama.cpp.
* Cost of the change: ~1 h of script + tests on the laptop. Risk: a token for a rented box; mitigated by the narrow scope +
  revocation. If the scope / sign-in turns out not to be simple, keep the browser download (costs ~$0.12 per run).

Laptop (CPU only, no lock): generator v2 + tests ~half a day of work; generation ~1 min; pack ~5 min; upload ~0.2 GB
(~15-20 min at 10 MB/min; the agent data adds a few MB); eval as for v1 ~1.5-2 h of CPU time at 4 threads (incl. the agent sets
and the val_hard checkpoint check).

## Risks

* Mixing agent data may cost VLN accuracy (the plan prompt and the agent prompt differ); measured by the same rule.
* val_hard is still my templates: it is a better stop signal than val loss, not a held-out test. Blind v3 is spent after its
  Gazebo run; a v2 claim needs blind v4 (user).
* A 4-thread CPU eval is slow for the agent sets (~1 h per model); a lock-free GPU slot would cut it, but only when the user allows.

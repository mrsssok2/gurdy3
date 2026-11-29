# VLN planner, offline DEV (46 cases, NOT held-out): keyword vs LLM -- validator repair of a final 'pass' ON

Output `docs/results/data/vln_planner_dev/20261129_175826_repair`. Plan step only (no walking), lab4 world, brain/eval/vln_dev.py. 'fallback' = the runtime setting (keyword parser when the model fails / is rejected); 'alone' = the model only. Models unloaded at the end: still loaded = none.

| run | correct | calls | failed calls | rejected by the validator | repaired (final pass -> stop) | keyword used | latency p50 / p95 s | by type |
|---|---|---|---|---|---|---|---|---|
| gurdy-sft-400_alone_repair | 30/46 | 43 | 0 | 16 | 7 | 0 | 0.608 / 0.982 | object goal 5/5, room with X 4/6, sequential 4/4, past / through 6/6, relational 5/9, negation 0/7, failure 2/5, not nav 4/4 |
| gurdy-sft-400_fallback_repair | 45/46 | 43 | 0 | 16 | 7 | 15 | 0.748 / 1.348 | object goal 5/5, room with X 5/6, sequential 4/4, past / through 6/6, relational 9/9, negation 7/7, failure 5/5, not nav 4/4 |
| keyword | 46/46 | 0 | 0 | 0 | - | 42 | - | object goal 5/5, room with X 6/6, sequential 4/4, past / through 6/6, relational 9/9, negation 7/7, failure 5/5, not nav 4/4 |
| qwen3_1.7b_alone_repair | 28/46 | 43 | 0 | 16 | 7 | 0 | 0.546 / 0.848 | object goal 5/5, room with X 1/6, sequential 3/4, past / through 4/6, relational 6/9, negation 4/7, failure 1/5, not nav 4/4 |
| qwen3_1.7b_fallback_repair | 43/46 | 43 | 0 | 16 | 7 | 15 | 0.822 / 1.243 | object goal 5/5, room with X 5/6, sequential 4/4, past / through 5/6, relational 9/9, negation 6/7, failure 5/5, not nav 4/4 |

Caveat: the keyword parser was TUNED on this DEV set (2026-11-28), so its score is a ceiling, not a fair baseline; the LLMs never saw it.
Wrong cases per run: see the per-run JSON (`rows`, `why`, `raw`).

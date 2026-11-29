# VLN planner, offline DEV (46 cases, NOT held-out): keyword vs LLM

Output `docs/results/data/vln_planner_dev/20261129_170510`. Plan step only (no walking), lab4 world, brain/eval/vln_dev.py. 'fallback' = the runtime setting (keyword parser when the model fails / is rejected); 'alone' = the model only. Models unloaded at the end: still loaded = none.

| run | correct | calls | failed calls | rejected by the validator | keyword used | latency p50 / p95 s | by type |
|---|---|---|---|---|---|---|---|
| gurdy-sft-400_alone | 23/46 | 43 | 0 | 23 | 0 | 0.361 / 0.562 | object goal 3/5, room with X 4/6, sequential 3/4, past / through 4/6, relational 3/9, negation 0/7, failure 2/5, not nav 4/4 |
| gurdy-sft-400_fallback | 45/46 | 43 | 0 | 23 | 22 | 0.362 / 0.645 | object goal 5/5, room with X 5/6, sequential 4/4, past / through 6/6, relational 9/9, negation 7/7, failure 5/5, not nav 4/4 |
| keyword | 46/46 | 0 | 0 | 0 | 42 | - | object goal 5/5, room with X 6/6, sequential 4/4, past / through 6/6, relational 9/9, negation 7/7, failure 5/5, not nav 4/4 |
| qwen3_1.7b_alone | 21/46 | 43 | 0 | 23 | 0 | 0.513 / 0.782 | object goal 1/5, room with X 1/6, sequential 2/4, past / through 4/6, relational 5/9, negation 3/7, failure 1/5, not nav 4/4 |
| qwen3_1.7b_fallback | 43/46 | 43 | 0 | 23 | 22 | 0.527 / 0.75 | object goal 5/5, room with X 5/6, sequential 4/4, past / through 5/6, relational 9/9, negation 6/7, failure 5/5, not nav 4/4 |

Caveat: the keyword parser was TUNED on this DEV set (2026-11-28), so its score is a ceiling, not a fair baseline; the LLMs never saw it.
Wrong cases per run: see the per-run JSON (`rows`, `why`, `raw`).

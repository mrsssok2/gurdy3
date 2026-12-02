# Why the VLN planner writes no relation targets: the JSON schema (2026-12-02, CPU check, DEV data only)

Question from `vln_sft_v2.md`: why do gurdy-vln-v1 / v2 produce relational plans 0/9 and 1/9 on DEV, when the training data had
relation pairs (v2: 660, with 54 wordings)?

Probe: `brain/eval/vln_relation_probe.py`. Two models (gurdy-sft-400, gurdy-vln-v2) answered the 9 DEV relational instructions plus
8 relation pairs from the v2 val set (training distribution, exact system + user). Each answered once WITH the production JSON
schema as Ollama's `format` and once WITHOUT it (free JSON mode). Setup: CPU-only Ollama on :11437, 4 threads, nice 19.
Output: `data/vln_relation_probe/probe.log` / `probe.json`.

| model | schema | DEV relational: writes a relation / the right one | v2 val relation pairs: relation / right |
|---|---|---|---|
| gurdy-sft-400 | ON (production) | **0/9** | **0/8** |
| gurdy-sft-400 | off | 9/9 / 9/9 | 7/8 / 5/8 |
| gurdy-vln-v2 | ON (production) | **0/9** | **0/8** |
| gurdy-vln-v2 | off | 8/9 / 8/9 | 8/8 / 8/8 |

**Cause:** under the production schema the models never emit a relation target. Both models know relations: without the schema
they write them (v2 8/8 on its own val distribution). The fine-tunes' "relations 0/9 / 1/9" therefore measured the schema, not the
training data. That applies also to sft-400's 5/9 alone: those passes are cases where a plain stop or an error code happens to
satisfy the expectation.

## Schema variants (gurdy-sft-400, the 9 DEV relational; `data/vln_relation_probe/schema_variants_last.py` is the last variant set)

| target schema | relation written |
|---|---|
| production (anyOf: room, object, room_with, relation x2) | 0/9 |
| relation alternatives moved first | 0/9 |
| the two relation alternatives merged into one | 0/9 |
| no `additionalProperties: false` anywhere | 0/9 |
| no minItems / maxItems on `of` | 0/9 |
| relation + ONE other alternative (object, room or room_with) | 0/9 each |
| relation alternatives ONLY | 9/9 |
| target = plain `{"type": "object"}` (no anyOf) | 9/9 |

The grammar can produce a relation (relation-only: 9/9). But as soon as any other target alternative sits next to it in the
`anyOf`, the constrained answer never picks it. The key order of the free answers matches the schema (`relation`, then `of`).
**The mechanism inside Ollama's schema-to-grammar sampling is NOT established.**

## What this means (no change made)

- Every VLN number so far that used the schema has this limit built in: DEV, regression, the blind v1 / v2 frozen results, and
  the fine-tune decisions. Frozen results are not re-scored.
- **Tonight's blind v3 Gazebo run uses the frozen config (schema on). It is not changed.**
- A possible fix is a flag, default off, for the user to decide on: constrain only the plan's outer shape and leave `target`
  as a plain object. The validator already checks every target. It would need the usual DEV 46 + regression v1/v2 + safety-suite
  run before any use. The SFT decisions would also look different: v2 might pass with it, but that needs a new pre-registered
  comparison, not a re-score.

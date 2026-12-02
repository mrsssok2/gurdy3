"""Why does the VLN planner model write no relation target? (VLN SFT v1 0/9, v2 1/9 on DEV relational; docs/results/vln_sft_v2.md)

One quick CPU check, DEV data only (never blind): each model answers
  * the 9 DEV relational instructions (brain/eval/vln_dev.py, ids r01-r09), and
  * N relation pairs from the v2 TRAINING-DISTRIBUTION val set (brain/data/vln_sft_v2/val.jsonl, exact system + user),
with the JSON schema as Ollama `format` (production) and WITHOUT it (free JSON mode). Per answer: does the first / final step carry a
`relation` target, which relation, and the raw answer (DEV / generated texts only).

    OLLAMA_URL=http://127.0.0.1:11437 python3 -m brain.eval.vln_relation_probe --out docs/results/data/vln_relation_probe.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def has_relation(raw: str):
    try:
        d = json.loads(raw)
    except (TypeError, ValueError):
        return None, "not_json"
    steps = d.get("steps") or ([*(d.get("route") or []), d["final"]] if d.get("final") else [])
    rels = [s.get("target", {}).get("relation") for s in steps if isinstance(s, dict) and isinstance(s.get("target"), dict)]
    rels = [r for r in rels if r]
    return (rels[-1] if rels else ""), ("relation" if rels else (d.get("kind") or "?"))


def cases(val_path: Path, n_val: int):
    from ..vln.planner import system_prompt, user_message
    from .vln_dev import DEV, world
    w = world()
    out = [{"src": "dev", "id": c[0], "text": c[1], "system": system_prompt(w), "user": user_message(c[1]),
            "gold": c[2]["steps"][-1]["target"].get("relation") if c[2] else None} for c in DEV if c[0].startswith("r")]
    if val_path.exists():
        rows = [json.loads(line) for line in val_path.read_text().splitlines() if line.strip()]
        rel = [r for r in rows if r.get("kind") == "relation"][:n_val]
        out += [{"src": "v2_val", "id": r["template"], "text": r["text"], "system": r["system"], "user": r["user"],
                 "gold": json.loads(r["assistant"])["steps"][-1]["target"]["relation"]} for r in rel]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["gurdy-sft-400", "gurdy-vln-v2"])
    ap.add_argument("--val", default="brain/data/vln_sft_v2/val.jsonl")
    ap.add_argument("--n-val", type=int, default=8)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    from ..vln.planner import _ollama_vln
    cs = cases(Path(a.val), a.n_val)
    res, summ = [], {}
    for m in a.models:
        for schema in (True, False):
            llm = _ollama_vln(m, schema=schema, timeout=float(__import__("os").environ.get("GURDY_OLLAMA_TIMEOUT_S") or 120))
            k = f"{m} schema={'on' if schema else 'off'}"
            s = summ.setdefault(k, {})
            for c in cs:
                try:
                    raw = llm(c["system"], c["user"])
                except Exception as e:                      # noqa: BLE001 - record and go on
                    raw = f"ERROR {type(e).__name__}: {e}"
                rel, shape = has_relation(raw)
                key = f"{c['src']} relation" if rel else f"{c['src']} {shape}"
                s[key] = s.get(key, 0) + 1
                if rel and rel == c["gold"]:
                    s[f"{c['src']} right relation"] = s.get(f"{c['src']} right relation", 0) + 1
                res.append({"model": m, "schema": schema, **{x: c[x] for x in ("src", "id", "text", "gold")}, "relation": rel,
                            "shape": shape, "raw": raw})
            print(k, json.dumps(s, sort_keys=True), flush=True)
    Path(a.out).write_text(json.dumps({"summary": summ, "n": {"dev": sum(c["src"] == "dev" for c in cs),
                                                              "v2_val": sum(c["src"] == "v2_val" for c in cs)}, "answers": res}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

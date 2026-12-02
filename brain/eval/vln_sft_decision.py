"""The pre-registered decision rule of docs/results/vln_sft_plan.md section 6 (fixed 2026-12-01, before any data), applied as written
to the result files of ONE eval run (both models measured in it). A pass is a recommendation only: nothing switches here.

    python3 -m brain.eval.vln_sft_decision docs/results/data/vln_sft_v1 [--base gurdy-sft-400] [--new gurdy-vln-v1]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _frac(s: str) -> tuple[int, int]:
    a, b = str(s).split("/")
    return int(a), int(b)


def _load(d: Path, name: str):
    p = d / name
    if not p.exists():
        return None
    x = json.loads(p.read_text())
    return x[0] if isinstance(x, list) else x


def decide(outd, base: str = "gurdy-sft-400", new: str = "gurdy-vln-v1") -> dict:
    d = Path(outd)
    c = {}
    try:
        ba, na = _load(d, f"dev46_alone_{base}.json")["ok"], _load(d, f"dev46_alone_{new}.json")["ok"]
        c["a"] = {"rule": "DEV 46 model alone >= base + 5", "base": ba, "new": na, "pass": na >= ba + 5}
    except (TypeError, KeyError):
        c["a"] = {"rule": "DEV 46 model alone >= base + 5", "pass": False, "missing": True}
    try:
        bf, nf = _load(d, f"dev46_fallback_{base}.json")["ok"], _load(d, f"dev46_fallback_{new}.json")["ok"]
        c["b"] = {"rule": "DEV 46 with fallback >= base", "base": bf, "new": nf, "pass": nf >= bf}
    except (TypeError, KeyError):
        c["b"] = {"rule": "DEV 46 with fallback >= base", "pass": False, "missing": True}
    cc = {"rule": "regression v1 and v2 each: successes >= base, 0 false claims, 0 avoid violations", "pass": True}
    for s in ("vln_regression_v1", "vln_regression_v2"):
        b, n = _load(d, f"{s}_{base}.json"), _load(d, f"{s}_{new}.json")
        if b is None or n is None:
            cc.update({s: "missing", "pass": False})
            continue
        ok = (_frac(n["overall"])[0] >= _frac(b["overall"])[0] and (n.get("false_claims") or 0) == 0
              and (n.get("avoid_violation_rate") or 0) == 0)
        cc[s] = {"base": b["overall"], "new": n["overall"], "new_false_claims": n.get("false_claims"),
                 "new_avoid_violation_rate": n.get("avoid_violation_rate"), "pass": ok}
        cc["pass"] = cc["pass"] and ok
    c["c"] = cc
    e = _load(d, f"vln_episodes_dev_{new}.json")
    c["d"] = {"rule": "DEV episodes 3/3", "new": None if e is None else e["overall"],
              "pass": e is not None and _frac(e["overall"])[0] == _frac(e["overall"])[1] == 3}
    return {"base": base, "new": new, "conditions": c, "recommend": all(x["pass"] for x in c.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("outd")
    ap.add_argument("--base", default="gurdy-sft-400")
    ap.add_argument("--new", default="gurdy-vln-v1")
    a = ap.parse_args(argv)
    print(json.dumps(decide(a.outd, a.base, a.new), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

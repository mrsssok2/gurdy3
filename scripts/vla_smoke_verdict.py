#!/usr/bin/env python3
"""Pass / fail of the VLA recording smoke (criteria fixed in gurdy_core.demo_recorder.SMOKE_*). Exit 0 = pass.
    scripts/vla_smoke_verdict.py OUT_ROOT [--json OUT.json]"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gurdy_core"))
from gurdy_core.demo_recorder import smoke_verdict  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    chunks = sorted(Path(a.root).glob("chunk_*"))                  # vla_record_night.sh writes OUT_ROOT/chunk_<seed>/
    v = smoke_verdict(chunks[0] if chunks else Path(a.root))
    print(json.dumps(v))
    if a.json:
        Path(a.json).write_text(json.dumps(v, indent=1))
    return 0 if v["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

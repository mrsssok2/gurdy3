"""Colour match replayed on EVERY committed fetch sighting log (vision/replay_color_match.py): the tolerant rule adds no wrong-object
match for any class x colour query, and finds the orange cones the detector confirmed as brown (INC-20261129-05)."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "docs/results/data"


def dirs():
    out = [D / "overnight_1128", D / "retest_1129", D / "retest_1129b_r1", D / "retest_1129b_r2"] + sorted(p for p in D.glob("smoke_1128*/*") if (p / "fetch/tries.jsonl").exists())
    out += sorted(p for p in D.glob("demo_bring_1128*") if (p / "result.json").exists() and (p / "raw/chat/sightings.jsonl").exists())
    return [p for p in out if p.exists()]


@pytest.fixture(scope="module")
def rows():
    if not (D / "retest_1129/fetch/mini_cone_3/chat/sightings.jsonl").exists():
        pytest.skip("fetch sighting logs not in this checkout")
    spec = importlib.util.spec_from_file_location("rcm", ROOT / "vision/replay_color_match.py")
    R = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(R)
    rows = R.replay([str(p) for p in dirs()])
    keyed = {r["key"]: r for r in rows}
    assert len(keyed) == len(rows)                                   # keys unique (smoke runs reuse try names)
    return keyed


def test_no_new_wrong_object_match_anywhere(rows):
    assert len(rows) >= 54                                           # 15 overnight + 6 + 4 retest + 15 smoke + 14 demo (2026-11-29)
    assert sum(r["new"][1] for r in rows.values()) == sum(r["old"][1] for r in rows.values())
    for k, r in rows.items():
        assert r["new"][1] <= r["old"][1], k
        assert r["new"][0] >= r["old"][0], k


def test_brown_confirmed_orange_cones_are_found(rows):
    for k in ("retest_1129/mini_cone_3", "retest_1129b_r1/mini_cone_3"):     # 3 / 2 orange votes on a brown track
        r = rows[k]
        assert r["target_first_s"]["old"] is None and r["target_first_s"]["new"] is not None, k
    for k in ("overnight_1128/mini_cone_1", "retest_1129/mini_cone_1"):
        assert rows[k]["target_first_s"]["new"] < rows[k]["target_first_s"]["old"], k

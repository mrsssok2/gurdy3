"""Replay of every committed approach through the new split re-approach (scripts/approach_replay.py, INC-20261129-04)."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rows():
    if not (ROOT / "docs/results/data/retest_1129/fetch/mini_toolbox_3/chat/attempts_align.jsonl").exists():
        pytest.skip("fetch logs not in this checkout")
    spec = importlib.util.spec_from_file_location("ar", ROOT / "scripts/approach_replay.py")
    A = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(A)
    return {r["try"]: r for r in A.records(ROOT / "docs/results/data")}, A


def test_the_two_toolbox_falls_would_move_sideways_only_clear_of_the_rear_feet(rows):
    rs, A = rows
    for k in ("overnight_1128/fetch/mini_toolbox_2", "retest_1129/fetch/mini_toolbox_3"):
        r = rs[k]
        assert r["fell"] and r["split"] == 1 and r["old_gap"] < 0.06 and r["new_gap"] >= A.RA.CLEAR - 1e-9, k


def test_no_sideways_move_above_the_cap_near_the_feet_in_any_replayed_approach(rows):
    rs, A = rows
    assert len(rs) >= 20
    for r in rs.values():
        if r["split"]:
            assert r["new_gap"] >= A.RA.CLEAR - 1e-9, r

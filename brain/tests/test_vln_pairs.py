"""brain/data_gen/vln_pairs.py: synthetic instruction -> plan pairs for the VLN planner LoRA (docs/results/vln_sft_plan.md).

Gold plans are built by code from the sampled structure; every kept pair passes the real validator the way its kind expects; the
contamination guard keeps DEV / episodes / regression texts (and near copies) out; train and val use disjoint templates AND worlds."""
import json
from pathlib import Path

import pytest

from brain.data_gen import vln_pairs as vp
from brain.vln.plan import schema_ok, validate
from brain.vln.planner import system_prompt, user_message

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def small():
    return vp.generate(seed=7, n_train=400, n_val=80)


# ---------------------------------------------------------------- worlds
@pytest.mark.parametrize("seed", range(12))
def test_procedural_world_is_connected_and_objects_sit_inside_rooms(seed):
    import random
    w = vp.procedural_world(random.Random(seed))
    assert 3 <= len(w.rooms) <= 6
    rooms = sorted(w.rooms)
    assert all(w.room_route(rooms[0], r) for r in rooms)               # every room reachable through doors
    for o in w.objects:
        assert w.room_of(o["x"], o["y"], 0.5) is not None
    assert w.room_of(*w.robot[:2]) is not None
    for n in w.names:                                                  # spoken names never contain a class / colour / 'room'
        assert not set(n.split()) & (set(vp.WORDS) | set(vp.COLOURS) | {"room"})


def test_procedural_world_is_deterministic():
    import random
    a, b = vp.procedural_world(random.Random(3)), vp.procedural_world(random.Random(3))
    assert (a.rooms, a.doors, a.objects, a.robot, a.names) == (b.rooms, b.doors, b.objects, b.robot, b.names)


# ---------------------------------------------------------------- pairs
def test_every_pair_has_the_inference_prompt_and_a_schema_valid_answer(small):
    train, val, meta = small
    for ex in train + val:
        assert set(ex) >= {"system", "user", "assistant", "kind", "template", "world", "text"}
        assert ex["user"] == user_message(ex["text"])
        d = json.loads(ex["assistant"])
        assert schema_ok(d)
        assert "CLASSES:" in ex["system"] and "ROOMS ON THIS MAP:" in ex["system"] and "{rooms}" not in ex["system"]


def test_every_pair_passes_the_validator_the_way_its_kind_expects(small):
    train, val, meta = small
    for ex in train + val:
        w = vp.world_from_id(ex["world"])
        assert ex["system"] == system_prompt(w)
        p = validate(ex["assistant"], ex["text"], w, goal_role=True)
        exp = vp.EXPECT[ex["kind"]]
        if exp == "ok":
            assert p.ok, (ex["text"], p.error, p.notes)
        else:
            assert p.error == exp, (ex["text"], p.error)


def test_about_a_quarter_are_not_walks(small):
    train, val, meta = small
    share = sum(ex["kind"] == "none" for ex in train) / len(train)
    assert 0.20 <= share <= 0.30


def test_every_kind_is_present(small):
    train, val, meta = small
    assert {ex["kind"] for ex in train} == set(vp.EXPECT)


def test_walk_texts_never_use_verbs_that_must_not_trigger_vln(small):
    train, val, meta = small
    for ex in train + val:
        if ex["kind"] != "none":
            t = ex["text"].lower()
            assert "reach" not in t and "return to" not in t and "go home" not in t


def test_train_and_val_share_no_template_and_no_world(small):
    train, val, meta = small
    assert {e["template"] for e in train}.isdisjoint({e["template"] for e in val})
    assert {e["world"] for e in train}.isdisjoint({e["world"] for e in val})
    assert len(train) == 400 and len(val) == 80


def test_lab4_is_in_train_with_and_without_room_names(small):
    train, val, meta = small
    worlds = {e["world"].split("/")[0] for e in train}
    assert "lab4" in worlds and "lab4_letters" in worlds


def test_generation_is_deterministic():
    a = vp.generate(seed=3, n_train=60, n_val=12)
    b = vp.generate(seed=3, n_train=60, n_val=12)
    assert a[0] == b[0] and a[1] == b[1]


# ---------------------------------------------------------------- contamination guard
def test_guard_reads_only_dev_and_regression_files():
    for f in vp.GUARD_FILES:
        assert "blind" not in f.lower() and "heldout" not in f.lower()
        assert (ROOT / f).exists(), f


def test_guard_texts_include_dev_episodes_and_both_regression_sets():
    g = vp.guard_texts()
    assert "go to the red barrel" in g                               # DEV 46 (o01)
    assert "head into room b" in g                                     # regression v2 (c01)
    assert len(g) >= 46 + 3 + 22 + 22 - 5                             # a few texts may repeat across sets


@pytest.mark.parametrize("text,hit", [("Go to the red barrel.", True), ("go to the red barrel please", True),
                                      ("go to the blue barrel", False), ("walk into the kitchen", False)])
def test_guard_exact_and_near_copies(text, hit):
    g = vp.guard_texts()
    assert vp.contaminated(text, g, vp.guard_tokens(g)) is hit


def test_no_kept_pair_is_a_guard_text_or_a_near_copy(small):
    train, val, meta = small
    g = vp.guard_texts()
    toks = vp.guard_tokens(g)
    assert not any(vp.contaminated(e["text"], g, toks) for e in train + val)
    assert meta["guard_hits"] >= 0


def test_meta_records_seed_counts_drops_and_guard_hits(small):
    train, val, meta = small
    assert meta["seed"] == 7
    assert sum(meta["counts"]["train"].values()) == 400 and sum(meta["counts"]["val"].values()) == 80
    assert set(meta) >= {"drops", "guard_hits", "guard_files", "templates", "worlds"}


def test_cli_writes_the_files_the_pack_needs(tmp_path):
    vp.main(["--out", str(tmp_path), "--seed", "1", "--n-train", "40", "--n-val", "10"])
    for f in ("train.jsonl", "val.jsonl", "gen_meta.json"):
        assert (tmp_path / f).exists()
    assert len((tmp_path / "train.jsonl").read_text().splitlines()) == 40


# ---------------------------------------------------------------- sft.py: per-example system prompt
class FakeTok:
    def __init__(self):
        self.seen = []

    def apply_chat_template(self, msgs, **kw):
        self.seen.append(msgs[0]["content"])
        return msgs[0]["content"] + "|" + msgs[1]["content"]

    def __call__(self, s, add_special_tokens=False):
        return {"input_ids": list(range(len(s.split())))}


def test_sft_uses_the_example_system_when_present():
    from brain.train import sft
    tok = FakeTok()
    sft.encode_example(tok, "RUN WIDE", {"user": "u", "assistant": "a", "system": "PER EXAMPLE"}, 4096)
    sft.encode_example(tok, "RUN WIDE", {"user": "u", "assistant": "a"}, 4096)
    assert tok.seen == ["PER EXAMPLE", "RUN WIDE"]


def test_sft_needs_no_system_file_when_every_example_has_one():
    from brain.train import sft
    with pytest.raises(ValueError):
        sft.encode_example(FakeTok(), None, {"user": "u", "assistant": "a"}, 4096)


# ---------------------------------------------------------------- sft.py: early stop on val loss (VLN SFT v2)
def test_early_stop_waits_patience_evals_without_improvement():
    from brain.train.sft import EarlyStop
    es = EarlyStop(patience=3)
    assert [es.update(s, v) for s, v in [(50, 0.5), (100, 0.4), (150, 0.41), (200, 0.42)]] == [False] * 4
    assert es.best == 0.4 and es.best_step == 100
    assert es.update(250, 0.45) is True                       # 3rd eval in a row without a new best


def test_early_stop_improvement_resets_and_zero_patience_never_stops():
    from brain.train.sft import EarlyStop
    es = EarlyStop(patience=2)
    assert not es.update(1, 1.0) and not es.update(2, 1.1) and not es.update(3, 0.9) and not es.update(4, 0.95)
    assert es.update(5, 0.99) is True and es.best_step == 3
    off = EarlyStop(patience=0)
    assert not any(off.update(s, 1.0 + s) for s in range(20))


def test_sft_has_the_early_stop_flag():
    src = (ROOT / "brain/train/sft.py").read_text()
    assert '"--early-stop-patience"' in src and "early_stop" in src

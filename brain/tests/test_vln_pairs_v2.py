"""brain/data_gen/vln_pairs_v2.py: VLN SFT v2 data (docs/results/vln_sft_v2_proposal.md). Against v1's failures: no lab4 world,
random room names / layouts (3-8 rooms), ~15 % of walks are relations with many wordings, `in_room` only when the user named the
room, the original agent SFT data mixed in, guard = v1 guard + blind v3 by HASH only (never printed, never stored as text)."""
import json
import random

import pytest

from brain.data_gen import vln_pairs as v1
from brain.data_gen import vln_pairs_v2 as v2
from brain.vln.plan import validate
from brain.vln.planner import system_prompt


def fake_agent_dir(d):
    """Stand-in for brain/data/full (gitignored): agent SFT rows (no per-example system) in 4 families + system.txt."""
    d.mkdir(parents=True, exist_ok=True)
    for name, n in (("train.jsonl", 400), ("val.jsonl", 80)):
        with open(d / name, "w") as f:
            for i in range(n):
                f.write(json.dumps({"family": f"fam{i % 4}", "user": f"TASK: plan USER SAID: c{i}", "assistant": '{"calls":[]}',
                                    "id": f"{name}-{i}"}) + "\n")
    (d / "system.txt").write_text("AGENT SYSTEM PROMPT")
    return d


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    return v2.generate(seed=5, n_train=500, n_val=100, agent_dir=fake_agent_dir(tmp_path_factory.mktemp("agent")))


@pytest.mark.parametrize("seed", range(15))
def test_worlds_3_to_8_rooms_connected_names_clean(seed):
    w = v2.procedural_world(random.Random(seed))
    assert 3 <= len(w.rooms) <= 8
    rooms = sorted(w.rooms)
    assert all(w.room_route(rooms[0], r) for r in rooms)
    for o in w.objects:
        assert w.room_of(o["x"], o["y"], 0.5) is not None
    for n in w.names:
        assert not set(n.split()) & (set(v1.WORDS) | set(v1.COLOURS) | {"room"}), n


def test_room_name_pool_is_large_and_has_multi_word_names():
    assert len(set(v2.ROOM_NAMES)) >= 120
    assert sum(" " in n for n in v2.ROOM_NAMES) >= 30


def test_sizes_vary_up_to_8_rooms():
    sizes = {len(v2.procedural_world(random.Random(s)).rooms) for s in range(200)}
    assert sizes == set(range(3, 9))


def test_no_lab4_world_in_v2(small):
    train, val, meta = small
    assert all(e["world"].startswith("proc2/") for e in train + val if e.get("source") != "agent_sft")


def test_every_vln_pair_passes_the_validator_as_its_kind_expects(small):
    train, val, meta = small
    for ex in train + val:
        if ex.get("source") == "agent_sft":
            continue
        w = v2.world_from_id(ex["world"])
        assert ex["system"] == system_prompt(w)
        p = validate(ex["assistant"], ex["text"], w, goal_role=True)
        exp = v1.EXPECT[ex["kind"]]
        assert (p.ok if exp == "ok" else p.error == exp), (ex["text"], p.error)


def test_in_room_only_when_the_user_named_the_room(small):
    train, val, meta = small

    def refs(t):
        if isinstance(t, dict):
            if "in_room" in t:
                yield t["in_room"]
            for v in t.values():
                yield from refs(v)
        elif isinstance(t, list):
            for v in t:
                yield from refs(v)
    for ex in train + val:
        if ex.get("source") == "agent_sft":
            continue
        for r in refs(json.loads(ex["assistant"])):
            assert r.lower() in ex["text"].lower(), (ex["text"], r)


def test_relation_share_and_wording_variety(small):
    train, val, meta = small
    vln = [e for e in train if e.get("source") != "agent_sft"]
    walks = [e for e in vln if v1.EXPECT[e["kind"]] == "ok"]
    rel = [e for e in walks if e["kind"] == "relation"]
    assert 0.12 <= len(rel) / len(walks) <= 0.19
    assert len(v2.T2["relation"]) >= 3 * len(v1.T["relation"])
    rels = {json.loads(e["assistant"])["steps"][-1]["target"]["relation"] for e in rel}
    assert rels == {"left_of", "right_of", "behind", "in_front_of", "next_to", "between"}


def test_agent_sft_examples_mixed_in(small):
    train, val, meta = small
    ag = [e for e in train if e.get("source") == "agent_sft"]
    assert 0.25 <= len(ag) / len(train) <= 0.35
    assert len({e["family"] for e in ag}) == 4                                        # stratified over families
    assert all("system" not in e and e["user"] and e["assistant"] for e in ag)     # run-wide system.txt (agent prompt)
    assert any(e.get("source") == "agent_sft" for e in val) and meta["agent_mix"]["train"] == len(ag)


def test_val_interleaves_vln_and_agent_so_a_prefix_has_both(small):
    train, val, meta = small
    head = val[:40]
    assert any(e.get("source") == "agent_sft" for e in head) and any(e.get("source") != "agent_sft" for e in head)


def test_train_val_disjoint_templates_and_worlds(small):
    train, val, meta = small
    t = [e for e in train if e.get("source") != "agent_sft"]
    v = [e for e in val if e.get("source") != "agent_sft"]
    assert {e["template"] for e in t}.isdisjoint({e["template"] for e in v})
    assert {e["world"] for e in t}.isdisjoint({e["world"] for e in v})


def test_blind_guard_is_hash_only(tmp_path):
    f = tmp_path / "suite.yaml"
    f.write_text("episodes:\n  - {id: x1, text: 'Go to the purple mannequin!'}\n")
    hs = v2.blind_hashes([f])
    assert hs and all(len(h) == 64 for h in hs)
    assert "purple" not in json.dumps(sorted(hs))
    assert v2.blind_hit("go to the purple mannequin", hs) and not v2.blind_hit("go to the red mannequin", hs)


def test_meta_never_contains_blind_texts(small):
    train, val, meta = small
    s = json.dumps(meta)
    assert "blind_files" in meta and "blind_hits" in meta
    assert not any(h in s for h in v2.blind_hashes())            # not even the hashes are stored


def test_no_pair_is_a_guard_text(small):
    train, val, meta = small
    g = v1.guard_texts()
    toks = v1.guard_tokens(g)
    hs = v2.blind_hashes()
    for e in train + val:
        if e.get("source") == "agent_sft":
            continue
        assert not v1.contaminated(e["text"], g, toks) and not v2.blind_hit(e["text"], hs)


def test_cli_writes_pack_files(tmp_path):
    v2.main(["--out", str(tmp_path / "o"), "--seed", "2", "--n-train", "60", "--n-val", "20", "--agent-dir", str(fake_agent_dir(tmp_path / "a"))])
    for f in ("train.jsonl", "val.jsonl", "gen_meta.json", "system.txt"):
        assert (tmp_path / "o" / f).exists()
    assert (tmp_path / "o" / "system.txt").read_text() == "AGENT SYSTEM PROMPT"

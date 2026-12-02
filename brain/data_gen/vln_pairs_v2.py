"""VLN SFT v2 data (docs/results/vln_sft_v2_proposal.md): v1's generator (brain/data_gen/vln_pairs.py, unchanged) with the changes
against v1's failures (docs/results/vln_sft_v1.md):

* NO lab4 world: procedural worlds only, 3-8 rooms on random grid layouts, room names from a pool of ~150 (incl. 2-3 word names)
  in 70 % of worlds, letters otherwise. The model must read the room list.
* relations ~15 % of walks, with ~3x the v1 wordings (left / right / beside / by / behind / at the back of / in front of / facing /
  between / in the middle of / halfway between ...);
* `in_room` only when the user named the room (v1's gold already did this; now a test checks every pair);
* the original agent SFT data (brain/data/full, the data of gurdy-sft-400) mixed in: ~30 % of train, stratified by family, no
  per-example system (they use the run-wide agent system.txt, copied into the output dir); val interleaves VLN and agent rows so the
  periodic val loss (the early-stop signal) sees both.
* guard = v1's guard (DEV 46 / episodes / regression v1+v2, exact + 0.8 token-Jaccard) + blind v3 by HASH ONLY: sha256 of the
  normalised episode texts, computed in memory; no text is printed, logged or stored (gen_meta has the file names + hit count).

    python3 -m brain.data_gen.vln_pairs_v2 --out brain/data/vln_sft_v2 [--seed 0] [--n-train 6000] [--n-val 240] [--agent-dir brain/data/full]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

from ..vln.plan import COLOURS, WORDS, validate
from ..vln.planner import system_prompt, user_message
from ..vln.world import VLNWorld
from . import vln_pairs as v1

ROOT = v1.ROOT
BLIND_FILES = ("brain/eval/blind/vln_blind_v3.yaml",)
AGENT_SHARE = 2600 / 6000            # agent rows per VLN row in train (proposal: ~2,600 of 8,400)
AGENT_VAL_SHARE = 2 / 3              # val: 240 VLN + 160 agent

WEIGHTS = {"room": 8, "object": 12, "via_last": 7, "via_first": 7, "pass_room": 4, "avoid": 9, "relation": 11, "room_with": 5,
           "multi": 6, "not_found": 2, "ambiguous": 3, "unknown_room": 1, "impossible": 1, "none": 24}

_BAD = set(WORDS) | set(COLOURS) | {"room", "fire", "tool", "traffic"}
_RAW_NAMES = """kitchen office hallway lab garage workshop lounge library bedroom pantry studio laundry storeroom corridor lobby gym nursery
den foyer attic cellar basement porch veranda patio conservatory study parlour salon atrium gallery vestibule mudroom scullery larder
workroom classroom canteen cafeteria reception archive vault chapel ward clinic pharmacy server_closet boiler_house greenhouse_annex
sunroom bathroom washroom cloakroom wardrobe closet loft mezzanine terrace balcony courtyard annex wing hall auditorium theatre
cinema arcade bar bistro diner bakery butchery dairy stable barn shed hangar dock depot warehouse loading_bay mailroom printroom
copy_centre training_hall meeting_space break_area quiet_zone play_area reading_nook music_corner art_studio pottery_studio
recording_booth control_centre security_desk guard_post first_aid_station staff_lounge teachers_lounge visitors_area waiting_area
dining_hall banquet_hall ballroom sitting_area family_den games_area tv_lounge home_office guest_suite master_suite kids_corner
utility_area wash_bay paint_shop machine_shop electronics_bench robotics_bay sensor_lab test_bay assembly_line packing_area
shipping_desk front_desk back_office north_wing south_wing east_wing west_wing upper_landing lower_landing main_hall side_hall
old_library new_library small_office big_office corner_office open_office quiet_study map_area chart_house observatory
weather_station radio_shack boat_house pool_house garden_shed potting_shed wine_cellar root_cellar coal_store grain_store
seed_store herb_garden tea_house coffee_corner snack_bar juice_bar""".split()
ROOM_NAMES = sorted({n.replace("_", " ") for n in _RAW_NAMES if not set(n.replace("_", " ").split()) & _BAD})

# relation templates: (template, relation). {X} the landmark, {Y} the second one for 'between'.
T2_REL = [
    ("stop to the left of {X}", "left_of"), ("stop to the right of {X}", "right_of"), ("wait to the left of {X}", "left_of"),
    ("stand to the right of {X}", "right_of"), ("move to the left of {X}", "left_of"), ("head to the right of {X}", "right_of"),
    ("go to the left side of {X}", "left_of"), ("go to the right-hand side of {X}", "right_of"), ("park on the left of {X}", "left_of"),
    ("end up on the right of {X}", "right_of"), ("get to the left of {X} and stop", "left_of"), ("{X}, stop on its left", "left_of"),
    ("{X}, wait on its right side", "right_of"), ("on the left of {X}, stop there", "left_of"), ("stand left of {X}", "left_of"),
    ("stand right of {X}", "right_of"), ("pull up to the right of {X}", "right_of"), ("settle on the left-hand side of {X}", "left_of"),
    ("stand behind {X}", "behind"), ("go behind {X}", "behind"), ("stop at the back of {X}", "behind"),
    ("wait behind {X}", "behind"), ("go round to the back of {X}", "behind"), ("park behind {X}", "behind"),
    ("{X}, get behind it", "behind"), ("hide behind {X}", "behind"), ("end up behind {X}", "behind"),
    ("go in front of {X}", "in_front_of"), ("stop in front of {X}", "in_front_of"), ("wait in front of {X}", "in_front_of"),
    ("stand facing {X}, in front of it", "in_front_of"), ("park in front of {X}", "in_front_of"), ("{X}, stop in front of it", "in_front_of"),
    ("get in front of {X}", "in_front_of"), ("position yourself in front of {X}", "in_front_of"), ("come to a stop in front of {X}", "in_front_of"),
    ("go next to {X}", "next_to"), ("stop next to {X}", "next_to"), ("wait next to {X}", "next_to"), ("stand beside {X}", "next_to"),
    ("park beside {X}", "next_to"), ("stop right next to {X}", "next_to"), ("go and wait beside {X}", "next_to"),
    ("end up next to {X}", "next_to"), ("{X}, stop beside it", "next_to"), ("move alongside {X}", "next_to"),
    ("park between {X} and {Y}", "between"), ("go between {X} and {Y}", "between"), ("stand between {X} and {Y}", "between"),
    ("stop in the middle of {X} and {Y}", "between"), ("go halfway between {X} and {Y}", "between"),
    ("wait between {X} and {Y}", "between"), ("{X} and {Y}: stop between them", "between"), ("position yourself between {X} and {Y}", "between"),
]
T2 = {"relation": [t for t, _ in T2_REL]}


def _pool(kind):
    return v1.NONE if kind == "none" else T2[kind] if kind in T2 else v1.T[kind]


# ------------------------------------------------------------------ worlds
def _layout(rng, n):
    cells = [(0, 0)]
    while len(cells) < n:
        cx, cy = rng.choice(cells)
        dx, dy = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        c = (cx + dx, cy + dy)
        if c not in cells and abs(c[0]) <= 3 and abs(c[1]) <= 2:
            cells.append(c)
    mx, my = min(c[0] for c in cells), min(c[1] for c in cells)
    return [(x - mx, y - my) for x, y in cells]


def procedural_world(rng: random.Random) -> VLNWorld:
    """v1's world builder (vln_pairs.procedural_world) with 3-8 rooms on a random grid layout and names from ROOM_NAMES in 70 %
    of the worlds (v1: 60 % from 20 names)."""
    n = rng.randint(3, 8)
    cells = _layout(rng, n)
    w, h = rng.choice([3.5, 4.0, 4.5, 5.0]), rng.choice([3.5, 4.0, 4.5, 5.0])
    ox, oy = rng.uniform(-3, 0), rng.uniform(-3, 0)
    letters = [chr(ord("A") + i) for i in range(n)]
    rooms = {f"room {L}": (round(ox + cx * w, 2), round(oy + cy * h, 2), round(ox + (cx + 1) * w, 2), round(oy + (cy + 1) * h, 2))
             for L, (cx, cy) in zip(letters, cells)}
    adj = [(i, j) for i in range(n) for j in range(i + 1, n)
           if abs(cells[i][0] - cells[j][0]) + abs(cells[i][1] - cells[j][1]) == 1]
    rng.shuffle(adj)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            a = parent[a]
        return a
    edges = []
    for i, j in adj:
        if find(i) != find(j):
            parent[find(i)] = find(j)
            edges.append((i, j))
        elif rng.random() < 0.4:
            edges.append((i, j))
    doors = {}
    for i, j in sorted(edges):
        (xi, yi), (xj, yj) = cells[i], cells[j]
        if yi == yj:
            x = ox + max(xi, xj) * w
            y = oy + yi * h + h / 2 + rng.uniform(-(h / 2 - 0.9), h / 2 - 0.9)
        else:
            y = oy + max(yi, yj) * h
            x = ox + xi * w + w / 2 + rng.uniform(-(w / 2 - 0.9), w / 2 - 0.9)
        doors[f"{letters[i]}-{letters[j]}"] = (round(x, 2), round(y, 2))
    names = {}
    if rng.random() < 0.7:
        for L, nm in zip(letters, rng.sample(ROOM_NAMES, n)):
            if rng.random() < 0.8:
                names[nm] = f"room {L}"
    objs = []
    for _ in range(rng.randint(n + 2, 2 * n + 4)):
        for _try in range(30):
            room = rng.choice(sorted(rooms))
            a, b, c, d = rooms[room]
            x, y = round(rng.uniform(a + 0.7, c - 0.7), 2), round(rng.uniform(b + 0.7, d - 0.7), 2)
            if all((x - o["x"]) ** 2 + (y - o["y"]) ** 2 >= 1.1 ** 2 for o in objs) and \
                    all((x - dx) ** 2 + (y - dy) ** 2 >= 1.0 for dx, dy in doors.values()):
                cls = rng.choice(sorted(v1.SAY))
                objs.append({"id": len(objs) + 1, "class": cls, "color": rng.choice(v1.OBJ_COLOURS[cls]), "x": x, "y": y})
                break
    world = VLNWorld(rooms, doors, objs, (0.0, 0.0, 0.0), names=names, places=tuple(rooms))
    for _try in range(100):
        room = rng.choice(sorted(rooms))
        a, b, c, d = rooms[room]
        x, y = round(rng.uniform(a + 0.6, c - 0.6), 2), round(rng.uniform(b + 0.6, d - 0.6), 2)
        if world.free(x, y):
            world.robot = (x, y, round(rng.uniform(-3.14, 3.14), 2))
            break
    else:
        world.robot = (*world.centre(sorted(rooms)[0]), 0.0)
    return world


_WORLD_CACHE: dict[str, VLNWorld] = {}


def world_from_id(wid: str) -> VLNWorld:
    if wid not in _WORLD_CACHE:
        _WORLD_CACHE[wid] = procedural_world(random.Random(int(wid.rsplit("/", 1)[1])))
    return _WORLD_CACHE[wid]


# ------------------------------------------------------------------ pairs
def make_pair(rng, kind, ti, w):
    if kind == "relation":
        tpl, rel = T2_REL[ti]
        objs = list(w.objects)
        rng.shuffle(objs)

        def pick(exclude=()):
            for o in objs:
                if o["id"] not in exclude and (p := v1._obj_phrase(rng, w, o)) and "in_room" not in p[1]:
                    return o, p
            return None
        x = pick()
        if not x:
            return None
        xo, (xt, xref) = x
        if rel == "between":
            y = pick(exclude={xo["id"]})
            if not y or y[0]["class"] == xo["class"]:
                return None
            _, (yt, yref) = y
            text = v1._render(rng, tpl, {"X": xt, "Y": yt})
            return text[0].lower() + text[1:] if tpl.startswith("{") and rng.random() < 0.5 else text, \
                v1._go(v1._s("stop", {"relation": "between", "of": [xref, yref]}))
        return v1._render(rng, tpl, {"X": xt}), v1._go(v1._s("stop", {"relation": rel, "of": [xref]}))
    if kind == "unknown_room":
        missing = [chr(ord("A") + i) for i in range(12) if f"room {chr(ord('A') + i)}" not in w.rooms]
        room = f"room {rng.choice(missing)}"
        return v1._render(rng, v1.T[kind][ti], {"R": room}), v1._go(v1._s("enter", {"room": room}))
    return v1.make_pair(rng, kind, ti, w)


# ------------------------------------------------------------------ blind guard (hash only)
def _h(text: str) -> str:
    return hashlib.sha256(v1.norm(text).encode()).hexdigest()


def blind_hashes(files=None) -> set[str]:
    """sha256 of each normalised episode text of the blind suites, in memory only. Missing files -> nothing (CI)."""
    import yaml
    out = set()
    for f in files if files is not None else [ROOT / b for b in BLIND_FILES]:
        f = Path(f)
        if f.exists():
            out |= {_h(e["text"]) for e in (yaml.safe_load(f.read_text()) or {}).get("episodes", []) if "text" in e}
    return out


def blind_hit(text: str, hashes: set[str]) -> bool:
    return _h(text) in hashes


# ------------------------------------------------------------------ generation
def _one(rng, kind, split, worlds, g, gtoks, bh, meta, seen):
    ti = rng.choice([i for i in range(len(_pool(kind))) if v1.template_split(kind, i) == split])
    wid = rng.choice(worlds)
    w = world_from_id(wid)
    pair = make_pair(rng, kind, ti, w)
    if pair is None:
        meta["drops"]["structure"] = meta["drops"].get("structure", 0) + 1
        return None
    text, plan = pair
    if v1.contaminated(text, g, gtoks):
        meta["guard_hits"] += 1
        return None
    if blind_hit(text, bh):
        meta["blind_hits"] += 1
        return None
    raw = json.dumps(plan)
    p = validate(raw, text, w, goal_role=True)
    exp = v1.EXPECT[kind]
    if (exp == "ok" and not p.ok) or (exp != "ok" and p.error != exp):
        why = f"{kind}:{p.error or 'ok'}"
        meta["drops"][why] = meta["drops"].get(why, 0) + 1
        return None
    key = (v1.norm(text), wid)
    if key in seen:
        meta["drops"]["duplicate"] = meta["drops"].get("duplicate", 0) + 1
        return None
    seen.add(key)
    return {"system": system_prompt(w), "user": user_message(text), "assistant": raw, "kind": kind, "template": f"{kind}/{ti}",
            "world": wid, "text": text, "source": "vln_v2"}


def _agent_rows(rng, path: Path, n: int) -> list[dict]:
    """n rows stratified by family (round-robin over shuffled families), never a per-example system."""
    by = defaultdict(list)
    for line in path.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            by[r.get("family", "?")].append(r)
    fams = sorted(by)
    for f in fams:
        rng.shuffle(by[f])
    out, i = [], 0
    while len(out) < n and any(by.values()):
        f = fams[i % len(fams)]
        if by[f]:
            r = by[f].pop()
            out.append({"user": r["user"], "assistant": r["assistant"], "family": r.get("family", "?"), "id": r.get("id"),
                        "source": "agent_sft"})
        i += 1
    return out


def generate(seed: int = 0, n_train: int = 6000, n_val: int = 240, agent_dir="brain/data/full"):
    rng = random.Random(seed)
    g = v1.guard_texts()
    gtoks = v1.guard_tokens(g)
    bh = blind_hashes()
    kinds = list(WEIGHTS)
    tot = sum(WEIGHTS.values())
    train_worlds = [f"proc2/{seed * 100000 + i}" for i in range(600)]
    val_worlds = [f"proc2/{seed * 100000 + 70000 + i}" for i in range(80)]
    meta = {"version": "v2", "seed": seed, "counts": {"train": {}, "val": {}}, "drops": {}, "guard_hits": 0, "blind_hits": 0,
            "guard_files": list(v1.GUARD_FILES), "blind_files": list(BLIND_FILES), "blind_check": "sha256 of normalised text only",
            "jaccard_max": v1.JACCARD_MAX, "templates": {}, "worlds": {"train": len(train_worlds), "val": len(val_worlds)},
            "room_names": len(ROOM_NAMES), "weights": WEIGHTS}
    out = {"train": [], "val": []}
    seen = set()
    for split, n, worlds in (("train", n_train, train_worlds), ("val", n_val, val_worlds)):
        quota = {k: int(n * WEIGHTS[k] / tot) for k in kinds}
        for k in sorted(kinds, key=lambda k: -WEIGHTS[k])[: n - sum(quota.values())]:
            quota[k] += 1
        order_ = [k for k in kinds for _ in range(quota[k])]
        rng.shuffle(order_)
        for kind in order_:
            for _attempt in range(400):
                ex = _one(rng, kind, split, worlds, g, gtoks, bh, meta, seen)
                if ex is not None:
                    out[split].append(ex)
                    meta["counts"][split][kind] = meta["counts"][split].get(kind, 0) + 1
                    meta["templates"].setdefault(split, set()).add(ex["template"])
                    break
            else:
                raise RuntimeError(f"cannot make a {kind} pair for {split}")
    meta["templates"] = {k: len(v) for k, v in meta["templates"].items()}
    ad = Path(agent_dir)
    ag_train = _agent_rows(rng, ad / "train.jsonl", round(n_train * AGENT_SHARE))
    ag_val = _agent_rows(rng, ad / "val.jsonl", round(n_val * AGENT_VAL_SHARE))
    train = out["train"] + ag_train
    rng.shuffle(train)
    val, a, b = [], list(out["val"]), list(ag_val)                 # interleave: every prefix has both (periodic eval = a prefix)
    while a or b:
        if a:
            val.append(a.pop(0))
        if a and (not b or len(a) / max(1, len(b)) > 1.5):
            val.append(a.pop(0))
        if b:
            val.append(b.pop(0))
    meta["agent_mix"] = {"dir": str(agent_dir), "train": len(ag_train), "val": len(ag_val),
                         "families": len({r["family"] for r in ag_train})}
    return train, val, meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default="brain/data/vln_sft_v2")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n-train", type=int, default=6000)
    ap.add_argument("--n-val", type=int, default=240)
    ap.add_argument("--agent-dir", default="brain/data/full")
    a = ap.parse_args(argv)
    train, val, meta = generate(a.seed, a.n_train, a.n_val, a.agent_dir)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train.jsonl", train), ("val.jsonl", val)):
        with open(out / name, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    (out / "system.txt").write_text((Path(a.agent_dir) / "system.txt").read_text())      # agent rows: the run-wide agent prompt
    (out / "gen_meta.json").write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n")
    print(f"{out}: train {len(train)} (agent {meta['agent_mix']['train']}), val {len(val)} (agent {meta['agent_mix']['val']}), "
          f"guard hits {meta['guard_hits']}, blind hash hits {meta['blind_hits']}, drops {sum(meta['drops'].values())}")


if __name__ == "__main__":
    main()

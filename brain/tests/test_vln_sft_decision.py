"""brain/eval/vln_sft_decision.py: the pre-registered decision rule of docs/results/vln_sft_plan.md (section 6), applied as written:
(a) DEV 46 model alone >= base + 5; (b) DEV 46 with fallback >= base; (c) regression v1 and v2 each: successes >= base, 0 false
claims, 0 avoid violations; (d) DEV episodes 3/3. All four -> recommend (never switches anything)."""
import json

from brain.eval import vln_sft_decision as D

BASE, NEW = "gurdy-sft-400", "gurdy-vln-v1"


def write(tmp_path, new_alone=42, new_fb=45, reg=("21/22", "22/22"), fc=0, avoid=0.0, eps="3/3"):
    def dev(name, m, ok):
        (tmp_path / f"{name}_{m}.json").write_text(json.dumps([{"model": m, "n": 46, "ok": ok, "failures": 0}]))

    def suite(s, m, overall, fc_=0, av=0.0):
        (tmp_path / f"{s}_{m}.json").write_text(json.dumps({"overall": overall, "false_claims": fc_, "avoid_violation_rate": av,
                                                             "llm_failures": 0}))
    dev("dev46_alone", BASE, 37), dev("dev46_fallback", BASE, 45), dev("dev46_alone", NEW, new_alone), dev("dev46_fallback", NEW, new_fb)
    for m in (BASE, NEW):
        suite("vln_episodes_dev", m, "3/3" if m == BASE else eps)
        suite("vln_regression_v1", m, "21/22" if m == BASE else reg[0], fc if m == NEW else 0, avoid if m == NEW else 0.0)
        suite("vln_regression_v2", m, "22/22" if m == BASE else reg[1])
    return D.decide(tmp_path, BASE, NEW)


def test_all_pass_recommends(tmp_path):
    r = write(tmp_path)
    assert r["recommend"] is True and all(c["pass"] for c in r["conditions"].values())


def test_a_needs_plus_five(tmp_path):
    assert write(tmp_path, new_alone=41)["conditions"]["a"]["pass"] is False     # +4
    assert write(tmp_path, new_alone=42)["conditions"]["a"]["pass"] is True      # +5


def test_b_no_fewer_with_fallback(tmp_path):
    r = write(tmp_path, new_fb=44)
    assert r["conditions"]["b"]["pass"] is False and r["recommend"] is False


def test_c_successes_false_claims_and_avoid(tmp_path):
    assert write(tmp_path, reg=("20/22", "22/22"))["conditions"]["c"]["pass"] is False
    assert write(tmp_path, fc=1)["conditions"]["c"]["pass"] is False
    assert write(tmp_path, avoid=0.07)["conditions"]["c"]["pass"] is False


def test_d_episodes(tmp_path):
    assert write(tmp_path, eps="2/3")["conditions"]["d"]["pass"] is False


def test_missing_file_is_not_a_pass(tmp_path):
    write(tmp_path)
    (tmp_path / f"vln_regression_v2_{NEW}.json").unlink()
    r = D.decide(tmp_path, BASE, NEW)
    assert r["conditions"]["c"]["pass"] is False and r["recommend"] is False

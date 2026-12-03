"""Loader of the VLA held-out grasp suite (synthetic suites only; the real one is never opened by tests)."""
import yaml

from brain.eval.vla_grasp_suite import check, load, main


def write(tmp_path, cases, **top):
    p = tmp_path / "s.yaml"
    p.write_text(yaml.safe_dump({"name": "t", "author": "a", "written": "2026-12-03", "cases": cases, **top}))
    return p


def test_ok_and_load(tmp_path):
    p = write(tmp_path, [{"id": "g1", "object": "red_cube", "offset": [0.0, 0.05], "object_yaw_deg": 30, "note": "x"},
                         {"id": "g2", "object": "blue_can", "offset": [-0.05, 0.01], "object_xy": [3.5, 3.5]}])
    errs, n = check(p)
    assert n == 2 and errs in ([], ["g2: object_xy not free (wall / unknown within 0.6 m)"], ["g2: object_xy within 0.6 m of another object"])
    p = write(tmp_path, [{"id": "g1", "object": "red_cube", "offset": [0.0, 0.05]}])
    assert load(p)[0]["id"] == "g1" and main([str(p)]) == 0


def test_errors_by_id_without_values(tmp_path, capsys):
    p = write(tmp_path, [{"id": "a", "object": "purple_cube", "offset": [0.06, 0]},
                         {"id": "a", "object": "red_can", "offset": [0.03, 0.02], "object_yaw_deg": 200, "colour": "x"},
                         {"id": "c", "object": "red_can", "offset": [0, 0], "object_xy": [-1.99, -1.99]},
                         {"object": "red_can", "offset": [0.0]}])
    assert main([str(p)]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out == ["a: unknown object", "a: offset out of range", "a: duplicate id", "a: unknown field 'colour'",
                   "a: offset is one of today's grasp-test offsets", "a: object_yaw_deg not a number in -180..180",
                   "c: object_xy not free (wall / unknown within 0.6 m)", "(case #4): missing id",
                   "(case #4): offset missing or not 2 numbers"]
    assert not any("purple" in line or "0.06" in line for line in out)


def test_object_near_another(tmp_path):
    p = write(tmp_path, [{"id": "n", "object": "red_can", "offset": [0, 0], "object_xy": [1.2, -1.2]}])   # red_cube at (1.2, -1.4)
    assert "n: object_xy within 0.6 m of another object" in check(p)[0]

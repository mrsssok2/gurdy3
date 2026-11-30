"""Long-running batch / queue scripts keep their body in main() (INC-20261129-12).

bash reads a script by byte offset while it runs: two comment lines added to scripts/queue_1129_bc.sh during a run made the running
copy resume mid-line ('UMMARY_MD:-docs/results/overnight_1129_bc.md}: No such file or directory', rc 127). A function body is parsed
completely before it runs, so `main() { ...; }; main "$@"; exit $?` makes a running script immune to edits of its file.
"""
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WRAPPED = ["scripts/queue_1129_bc.sh", "scripts/queue_1129_retest.sh", "scripts/overnight_1129.sh", "scripts/overnight_1128.sh",
           "scripts/vln_eval.sh", "scripts/vlm_eval.sh", "scripts/vln_planner_dev.sh", "scripts/queue_1130.sh", "scripts/vln_blind_run.sh"]


@pytest.mark.parametrize("f", WRAPPED)
def test_body_is_inside_main(f):
    lines = (ROOT / f).read_text().splitlines()
    code = [(i, ln) for i, ln in enumerate(lines) if ln.strip() and not ln.lstrip().startswith("#")]
    assert code[0][1] == "main() {", f"{f}: first code line must open main(), got {code[0][1]!r}"
    assert code[-2][1] == "}" and code[-1][1] == 'main "$@"; exit $?', f"{f}: must end with '}}' + 'main \"$@\"; exit $?'"
    r = subprocess.run(["bash", "-n", str(ROOT / f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def unwrap(text: str) -> str:
    """The same script without the wrapper (the INC-20261129-12 state), for the control run."""
    lines = [ln for ln in text.splitlines(True) if not ln.startswith("# Body in main()") and not ln.startswith("# the running copy")]
    i = lines.index("main() {\n")
    assert lines[-2] == "}\n" and lines[-1] == 'main "$@"; exit $?\n'
    return "".join(lines[:i] + lines[i + 1:-2])


def run_and_edit(tmp_path, script_text: str):
    """A copy of the repo's scripts/ with this overnight_1129.sh; DRY run whose first VLN start fails -> a 3 s retry sleep; during
    the sleep 400 bytes of comments are inserted near the top of the RUNNING file."""
    repo = tmp_path / "repo"
    shutil.copytree(ROOT / "scripts", repo / "scripts", symlinks=True)
    s = repo / "scripts/overnight_1129.sh"
    s.write_text(script_text)
    s.chmod(0o755)
    out = tmp_path / "out"
    env = {k: v for k, v in os.environ.items() if not k.startswith("GPU_LOCK")}
    env.update({"DRY_RUN": "1", "SKIP_FETCH": "1", "DRY_FAIL": "vln:1", "RETRY_S": "3", "GPU_LOCK": str(tmp_path / "lock")})
    p = subprocess.Popen(["bash", "scripts/overnight_1129.sh", "--out", str(out)], cwd=repo, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    deadline = time.time() + 20
    log = out / "run.log"
    while time.time() < deadline and not (log.exists() and "failed to start (1/3)" in log.read_text()):
        time.sleep(0.05)
    assert log.exists() and "failed to start (1/3)" in log.read_text(), "the DRY run never reached the retry sleep"
    head, rest = s.read_text().split("\n", 1)
    s.write_text(head + "\n" + "# edited while running " + "x" * 370 + "\n" + rest)        # what an Edit during the run does
    so, se = p.communicate(timeout=60)
    ev = [json.loads(x) for x in (out / "events.jsonl").read_text().splitlines()] if (out / "events.jsonl").exists() else []
    return p.returncode, so + se, ev


def test_a_running_wrapped_script_is_immune_to_edits_of_its_file(tmp_path):
    rc, text, ev = run_and_edit(tmp_path, (ROOT / "scripts/overnight_1129.sh").read_text())
    assert rc == 0, text[-2000:]
    assert not re.search(r"command not found|No such file or directory|syntax error", text), text[-2000:]
    ends = [(e["block"], e["rc"]) for e in ev if e["type"] == "block_end"]
    assert [b for b, _ in ends] == ["vln", "vln", "vlm"] and ends[-1][1] == "0"
    assert any(e["type"] == "ollama_unloaded" for e in ev)                     # ran to its end, after the edit


def test_control_the_unwrapped_script_breaks_under_the_same_edit(tmp_path):
    """Shows the test above can fail: the old (unwrapped) layout does not finish its flow after the same edit."""
    rc, text, ev = run_and_edit(tmp_path, unwrap((ROOT / "scripts/overnight_1129.sh").read_text()))
    finished = [e for e in ev if e["type"] == "ollama_unloaded"] and [e for e in ev if e["type"] == "block_end" and e["block"] == "vlm"]
    assert rc != 0 or re.search(r"command not found|No such file or directory|syntax error", text) or not finished, text[-1500:]

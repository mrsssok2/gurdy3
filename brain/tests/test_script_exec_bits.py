"""Every script a batch EXECUTES must be executable, on disk AND in the git index (INC-20261129-07).

overnight_1129 lost blocks b) VLN and c) VLM: vln_dev_run.sh / vlm_eval.sh failed 3x with rc=126 (not executable). The repo has
core.filemode=false and the index recorded them as 100644, so the merge into main checked them out without the execute bit; the
DRY_RUN stubs replace the runners and never exec them. These tests follow the real call graph instead of stubbing it.
"""
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BATCHES = ["scripts/overnight_1129.sh", "scripts/overnight_1128.sh", "scripts/queue_1129_retest.sh", "scripts/queue_1129_bc.sh", "scripts/vln_planner_dev.sh"]
REF = re.compile(r"(?<![\w./-])(scripts/[\w./-]+\.(?:sh|py))")
# a reference preceded by one of these is run through an interpreter or sourced: no execute bit needed
NOT_EXEC = re.compile(r"(?:\bsource|(?:^|[\s;&|(])\.|\bbash|\bsh|\bpython3?|\$PY|\$P|\{PY\}|\$\{PY\}|\bcat|\bgrep|\bhead|\[ -[a-z]|\bgit \w+)\s+(?:-\S+\s+)*\"?$")


def code_lines(path: Path):
    for ln in path.read_text().splitlines():
        s = ln.lstrip()
        if s.startswith("#"):
            continue
        yield ln.split(" # ")[0]


def executed_refs(path: Path) -> set[str]:
    """scripts/... references in `path` that are run directly (exec / plain command), not sourced or run via an interpreter."""
    out = set()
    for ln in code_lines(path):
        for m in REF.finditer(ln):
            if not NOT_EXEC.search(ln[:m.start()]):
                out.add(m.group(1))
    return out


def call_graph(roots) -> set[str]:
    seen, todo = set(), list(roots)
    while todo:
        f = todo.pop()
        if f in seen or not (ROOT / f).exists():
            continue
        seen.add(f)
        if f.endswith(".sh"):
            todo += sorted(executed_refs(ROOT / f))
            todo += [m.group(1) for ln in code_lines(ROOT / f) for m in REF.finditer(ln)
                     if m.group(1).endswith(".sh") and m.group(1) not in seen]          # sourced libs can exec scripts too
    return seen


def index_mode(f: str) -> str:
    r = subprocess.run(["git", "ls-files", "-s", "--", f], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.split()[0] if r.stdout.strip() else ""


def test_parser_sees_the_overnight_1129_callees():
    refs = executed_refs(ROOT / "scripts/overnight_1129.sh")
    assert {"scripts/overnight_1128.sh", "scripts/vln_dev_run.sh", "scripts/vlm_eval.sh"} <= refs
    assert "scripts/lib_overnight_1129_dryrun.sh" not in refs and "scripts/gpu_lock.sh" not in refs      # sourced
    assert "scripts/overnight_1129_report.py" not in refs                                                 # python3 ...
    assert "scripts/vln_eval.sh" in executed_refs(ROOT / "scripts/vln_dev_run.sh")                       # exec scripts/...


def executed_in_batches() -> list[str]:
    """The batches themselves + every script some script of their call graph runs directly."""
    ex = set(BATCHES)
    for g in call_graph(BATCHES):
        if g.endswith(".sh"):
            ex |= executed_refs(ROOT / g)
    return sorted(ex)


@pytest.mark.parametrize("f", executed_in_batches())
def test_every_script_the_batches_execute_is_executable(f):
    assert (ROOT / f).exists(), f"{f}: referenced but missing"
    assert (ROOT / f).read_text().startswith("#!"), f"{f}: no shebang"
    assert os.access(ROOT / f, os.X_OK), f"{f}: not executable on disk (chmod +x)"
    mode = index_mode(f)
    assert mode in ("", "100755"), f"{f}: git index mode {mode} (git update-index --chmod=+x; core.filemode=false hides it)"


def test_every_tracked_script_with_a_shebang_is_100755_in_git():
    files = subprocess.run(["git", "ls-files", "-s", "--", "scripts"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    bad = []
    for ln in files:
        mode, _, _, path = ln.split(maxsplit=3)
        p = ROOT / path
        if p.suffix in (".sh", ".py") and p.exists() and p.read_bytes()[:2] == b"#!" and mode != "100755":
            bad.append(path)
    assert not bad, f"tracked with a shebang but not executable in git: {bad}"


def test_overnight_1129_refuses_to_start_when_a_callee_is_not_executable(tmp_path):
    """The batch's own preflight (also in DRY_RUN): a non-executable callee stops it before the lock, with rc 126 and a clear line."""
    import shutil
    work = tmp_path / "repo"
    (work / "scripts").mkdir(parents=True)
    for f in ("overnight_1129.sh", "overnight_1128.sh", "vln_dev_run.sh", "vln_eval.sh", "vlm_eval.sh"):
        shutil.copy2(ROOT / "scripts" / f, work / "scripts" / f)
    os.chmod(work / "scripts/vlm_eval.sh", 0o644)
    p = subprocess.run(["bash", "scripts/overnight_1129.sh", "--out", str(tmp_path / "out")], cwd=work,
                       env={**os.environ, "DRY_RUN": "1"}, capture_output=True, text=True, timeout=60)
    assert p.returncode == 126, p.stdout + p.stderr
    assert "scripts/vlm_eval.sh is not executable" in p.stdout
    assert not (tmp_path / "out").exists()

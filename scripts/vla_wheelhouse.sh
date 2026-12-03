#!/usr/bin/env bash
# Flaky-network-proof build of gurdy3/vla:cuda (INC-20261203-06: 3 builds lost to dropped / corrupted downloads inside docker build).
#   1) resolve   in the base image (same python 3.11 + already-installed packages): pip install --dry-run --report -> the exact
#                list of wheels to install, with URL + sha256 (metadata only, small)                     -> WH/report.json
#   2) download  on the host with curl (resume -C -, retries), every file checked against its sha256; finished + verified files
#                are skipped, a bad file is deleted and fetched again; loops (ROUNDS) until all verified  -> WH/*.whl
#   3) build     docker build with the wheels bind-mounted, pip --no-index --find-links (RUN --network=none: no network at all)
# Re-runnable at any point. WH = docker/vla/wheels (git-ignored).  nohup scripts/vla_wheelhouse.sh all > ~/vla_wheelhouse.log 2>&1 &
# GPU lock (INC-20261203-07): resolve (docker run) and build (docker build) hold ~/projects/.gpu_lock for their duration; the host
# download needs no lock. Progress: scripts/vla_wheelhouse.sh status.  Body in main() (INC-20261129-12).
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local WH=docker/vla/wheels BASE=gurdy2/vision:cuda IMG=gurdy3/vla:cuda REQ='lerobot[smolvla]==0.4.2'
log() { echo "$(date -u '+%F %T') UTC $*"; }
mkdir -p "$WH"
source scripts/gpu_lock.sh
resolve() {
  [ -s "$WH/report.json" ] && { log "resolve: report.json exists (delete it to re-resolve)"; return 0; }
  gpu_lock_acquire "gurdy3:vla_wheelhouse_resolve" || return 1
  local i
  for i in 1 2 3 4 5 6 7 8; do
    log "resolve: try $i"
    # pip 26 reads only the dependency metadata (PEP 658) instead of whole wheels; the http cache lives on the host (WH/.pipcache),
    # so a retry reuses what a cut try fetched; each try is capped (RESOLVE_TIMEOUT_S, default 1800 s)
    timeout "${RESOLVE_TIMEOUT_S:-1800}" docker run --rm --name gurdy3_vla_resolve -v "$PWD/$WH:/wh" --entrypoint sh "$BASE" -c \
      "pip install -q --retries 20 --timeout 60 --cache-dir /wh/.pipcache 'pip==26.3' && pip install --dry-run --quiet --retries 20 --timeout 60 --cache-dir /wh/.pipcache --report /wh/report.tmp.json '$REQ' && mv /wh/report.tmp.json /wh/report.json" \
      && { gpu_lock_release; return 0; }
    docker rm -f gurdy3_vla_resolve >/dev/null 2>&1
    sleep 30
  done
  gpu_lock_release; log "resolve FAILED"; return 1; }
download() {
  python3 - "$WH" "${ROUNDS:-30}" <<'PY'
import hashlib, json, os, subprocess, sys, time
wh, rounds = sys.argv[1], int(sys.argv[2])
items = []
for it in json.load(open(os.path.join(wh, "report.json")))["install"]:
    d = it["download_info"]; url = d["url"]; sha = (d.get("archive_info") or {}).get("hashes", {}).get("sha256")
    items.append((url.split("/")[-1].split("#")[0], url, sha))
def ok(fn, sha):
    p = os.path.join(wh, fn)
    if not os.path.exists(p) or not sha: return False
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest() == sha
missing_hash = [fn for fn, _, sha in items if not sha]
if missing_hash: print("no sha256 in the report for:", missing_hash); sys.exit(2)
for r in range(1, rounds + 1):
    todo = [(fn, u, s) for fn, u, s in items if not ok(fn, s)]
    print(time.strftime("%F %T UTC", time.gmtime()), f"download round {r}: {len(items) - len(todo)}/{len(items)} verified, {len(todo)} to fetch", flush=True)
    if not todo: sys.exit(0)
    for fn, u, s in todo:
        part = os.path.join(wh, fn + ".part")
        subprocess.run(["curl", "-sS", "-L", "-C", "-", "--retry", "10", "--retry-delay", "5", "--retry-all-errors",
                        "--connect-timeout", "30", "--speed-limit", "1000", "--speed-time", "60", "-o", part, u])
        if os.path.exists(part):
            h = hashlib.sha256()
            with open(part, "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
            if h.hexdigest() == s:
                os.replace(part, os.path.join(wh, fn)); print("  ok", fn, flush=True)
            else:
                size = os.path.getsize(part)
                # incomplete -> keep the .part for resume next round; complete-size-but-wrong would loop: drop it after 2 GB / or if curl finished
                print("  not verified yet", fn, size, "bytes", flush=True)
                if r % 3 == 0: os.remove(part); print("  dropped .part (restart from 0)", fn, flush=True)
print("download: not all verified after", rounds, "rounds"); sys.exit(1)
PY
}
build() {
  log "build (no network)"
  gpu_lock_acquire "gurdy3:vla_wheelhouse_build" || return 1
  DOCKER_BUILDKIT=1 docker build -f docker/vla/Dockerfile.offline -t "$IMG" docker/vla && \
    docker run --rm --entrypoint python "$IMG" -c "import lerobot, torch; print('lerobot', lerobot.__version__, 'torch', torch.__version__)"; local rc=$?; gpu_lock_release; return $rc; }
status() {
  [ -s "$WH/report.json" ] || { echo "not resolved yet"; return 0; }
  python3 - "$WH" <<'PY'
import json, os, sys
wh = sys.argv[1]; it = json.load(open(os.path.join(wh, "report.json")))["install"]
fns = [i["download_info"]["url"].split("/")[-1].split("#")[0] for i in it]
done = [f for f in fns if os.path.exists(os.path.join(wh, f))]
part = sum(os.path.getsize(os.path.join(wh, f + ".part")) for f in fns if os.path.exists(os.path.join(wh, f + ".part")))
size = sum(os.path.getsize(os.path.join(wh, f)) for f in done)
print(f"{len(done)}/{len(fns)} wheels verified, {size / 2**20:.0f} MiB done, {part / 2**20:.0f} MiB partial")
PY
  docker image inspect "$IMG" >/dev/null 2>&1 && echo "image $IMG: BUILT" || echo "image $IMG: not built"; }
case "${1:-all}" in
  resolve) resolve ;; download) download ;; build) build ;; status) status ;;
  all) resolve && download && build && log "DONE: $IMG built from the local wheelhouse" ;;
  *) echo "usage: $0 all|resolve|download|build|status"; return 2 ;;
esac
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }

#!/usr/bin/env bash
# Needed-scans r4 (full_r4, needed_r4) again (user 2026-12-03): the 08:06 / 08:11 UTC attempts never started (INC-20261203-07).
# Runs only AFTER the VLA laptop inference check and the VLA eval: waits for the marker file VLA_DONE (default
# ~/.gurdy/vla_tonight.done; written when the VLA eval run ends, or `touch` it by hand), then the unchanged frozen job
# scripts/queue_needed_scans_c.sh (same ids, flags, detector check + sha; its own yield + quiet gate + GPU lock per round),
# no round starts unless it should end by NOT_AFTER_UTC (default 2026-12-04 02:30 UTC = 08:00 IST).
#   nohup scripts/queue_r4_after_vla.sh > /tmp/queue_r4_after_vla.out 2>&1 &
# Body in main() (INC-20261129-12).
main() {
set -uo pipefail
cd "$(dirname "$0")/.."
local M=${VLA_DONE:-$HOME/.gurdy/vla_tonight.done}
echo "$(date -u '+%F %T') waiting for $M"
until [ -e "$M" ]; do sleep 60; done
echo "$(date -u '+%F %T') $M present: starting r4"
RUNS="full_r4 needed_r4" NOT_BEFORE_UTC="$(date -u +'%F %H:%M')" NOT_AFTER_UTC="${NOT_AFTER_UTC:-2026-12-04 02:30}" \
  scripts/queue_needed_scans_c.sh
}
[ "${BASH_SOURCE[0]}" = "$0" ] && { main "$@"; exit $?; }

#!/usr/bin/env bash
# Runs a heavy command (a full test suite, an image build) when no other one is running on
# this machine, and otherwise waits its turn: `scripts/heavy.sh COMMAND [ARGS]`.
# Parallel sessions and worktrees share one lock. HEAVY_LOCK names another lock file, to
# take turns with other projects too.
set -euo pipefail
held="${HEAVY_HELD:-}"
export HEAVY_HELD=1 # A heavy command started by this one must not wait for it.
if [ -n "$held" ] || ! command -v flock >/dev/null; then exec "$@"; fi
lock="${HEAVY_LOCK:-${XDG_RUNTIME_DIR:-/tmp}/heavy.lock}"
flock --nonblock --conflict-exit-code 75 "$lock" true || echo "Waiting for another heavy job ($lock)" >&2
exec flock "$lock" "$@"

#!/usr/bin/env bash
# The browser test: the whole stack in Docker, loaded from saved sansad.in
# responses, with the clock stopped at 18 Dec 2026, 09:00 IST. It uses its own
# Compose project and ports (COMPOSE_PROJECT_NAME, WEB_PORT and API_PORT override
# them), and removes its containers and data when done.
# Photos are not loaded: only a stand-in for one Member's photo is saved.
#
# Today shows one of four states, so its tests each need their own day. Tests tagged
# with a state run after the others, with the read API restarted at that state's time.
set -euo pipefail
cd "$(dirname "$0")/.."

export DOGE_FIXED_NOW=2026-12-18T09:00:00+05:30
export WEB_PORT="${WEB_PORT:-3100}" API_PORT="${API_PORT:-8100}"
export SITE_URL="http://localhost:$WEB_PORT"
compose() { docker compose --project-name "${COMPOSE_PROJECT_NAME:-doge-browser-test}" "$@"; }
trap 'compose down --volumes --remove-orphans >/dev/null 2>&1' EXIT
# Runs the loader at a stopped clock, answering from saved responses.
load_at() {
  local now=$1
  shift
  compose run --rm --no-deps --env DOGE_FIXED_NOW="$now" --volume "$PWD/backend/tests/fixtures:/fixtures:ro" \
    api python -m doge.loader "$@"
}

# The calendar, the debate dates of each of its nine Sessions, the Member lists, the
# answers the offices step reads, every Sitting's attendance list, the Bills lists with the
# back covers of the Government Bills' texts, and the Lok Sabha's home page with its live
# video.
replays=(--replay /fixtures/session-dates-2026-12-18.json)
for session in 1 2 3 4 5 6 7 8 9; do
  replays+=(--replay "/fixtures/debate-dates-session-$session-2026-12-18.json")
done
for saved in members vacant-constituencies council-of-ministers positions-held speaker deputy-speaker \
  leader-of-opposition attendance bills-lok-sabha bills-rajya-sabha bill-texts; do
  replays+=(--replay "/fixtures/$saved-2026-12-18.json")
done
replays+=(--replay /fixtures/lok-sabha-home-2026-12-19.json)

# Each state's tag, and its day and time (IST), for the tests tagged with it. Outside any
# Session is the default day, 18 Dec 2026. The Sitting day comes last: it reads the papers
# of 21 Dec again, and its test shows when they were last read.
states=(
  "no-sitting 2025-02-02T10:00:00+05:30"   # a Sunday in the Budget Session 2025
  "recess 2025-03-07T10:00:00+05:30"       # the Budget Session 2025's Recess
  "sitting-day 2026-12-21T11:30:00+05:30"  # Session 9's first Sitting day
)
tags=()
for state in "${states[@]}"; do tags+=("${state%% *}"); done

compose up --detach --build --wait
load_at "$DOGE_FIXED_NOW" sessions members offices attendance bills video "${replays[@]}"
# The day papers each state's day would have seen, read at that day's time; and, for the
# Sitting pages' test, those of 1 Dec 2026 read that evening, which first reads 30 Nov.
# All five timestamps run in one container so Python and the fixture file load once.
paper_times=("$DOGE_FIXED_NOW" 2026-12-01T21:00:00+05:30)
for state in "${states[@]}"; do
  paper_times+=("${state#* }")
done
compose run --rm -T --no-deps --volume "$PWD/backend/tests/fixtures:/fixtures:ro" api python - "${paper_times[@]}" <<'PY'
import os, sys
from pathlib import Path
from doge.archive import RawArchive
from doge.clock import clock_from_env
from doge.db import make_engine
from doge.loader import load_papers
from doge.sansad import ReplayTransport, SavedResponse, SourceClient

engine = make_engine(os.environ["DATABASE_URL"])
transport = ReplayTransport(SavedResponse.from_file(Path("/fixtures/day-papers-2026-12-19.json")))
archive = RawArchive(engine)
for when in sys.argv[1:]:
    count = load_papers(engine, SourceClient(transport, archive, clock_from_env(when), min_interval_seconds=0))
    print(f"Loaded {count} day papers and uncorrected debates seen for the first time at {when}.")
PY

(cd frontend && BASE_URL="$SITE_URL" npx playwright test --grep-invert "@($(IFS='|'; echo "${tags[*]}"))\\b")
for state in "${states[@]}"; do
  DOGE_FIXED_NOW="${state#* }" compose up --detach --no-build --wait api
  (cd frontend && BASE_URL="$SITE_URL" npx playwright test --grep "@${state%% *}\\b")
done

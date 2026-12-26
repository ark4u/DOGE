#!/usr/bin/env bash
# The browser test: the whole stack in Docker, loaded from saved sansad.in
# responses, with the clock stopped at 18 Dec 2026, 09:00 IST. It uses its own
# Compose project and ports (COMPOSE_PROJECT_NAME, WEB_PORT and API_PORT override
# them), and removes its containers and data when done.
# Photos are not loaded: only a stand-in for one Member's photo is saved.
#
# Today shows one of four states, so its tests each need their own day. Tests tagged
# with a state run after the others, with the read API restarted at that state's time.
#
# Building and loading the stack takes most of the time. With KEEP_STACK=1 it is left up,
# to run a test again while fixing it, and the command to remove it is printed.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -z "${HEAVY_HELD:-}" ]; then exec scripts/heavy.sh "scripts/$(basename "$0")" "$@"; fi

export DOGE_FIXED_NOW=2026-12-18T09:00:00+05:30
export WEB_PORT="${WEB_PORT:-3100}" API_PORT="${API_PORT:-8100}"
export SITE_URL="http://localhost:$WEB_PORT"
compose() { docker compose --project-name "${COMPOSE_PROJECT_NAME:-doge-browser-test}" "$@"; }
finish() {
  if [ -z "${KEEP_STACK:-}" ]; then
    compose down --volumes --remove-orphans >/dev/null 2>&1
    return
  fi
  echo "The stack is still up. Run a test again:"
  echo "  (cd frontend && BASE_URL=$SITE_URL npx playwright test e2e/bills.spec.ts)"
  echo "and remove it when done:"
  echo "  docker compose --project-name ${COMPOSE_PROJECT_NAME:-doge-browser-test} down --volumes"
}
trap finish EXIT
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
for now in "$DOGE_FIXED_NOW" 2026-12-01T21:00:00+05:30; do
  load_at "$now" papers --replay /fixtures/day-papers-2026-12-19.json
done
for state in "${states[@]}"; do
  load_at "${state#* }" papers --replay /fixtures/day-papers-2026-12-19.json
done

(cd frontend && BASE_URL="$SITE_URL" npx playwright test --grep-invert "@($(IFS='|'; echo "${tags[*]}"))\\b")
for state in "${states[@]}"; do
  DOGE_FIXED_NOW="${state#* }" compose up --detach --wait api
  (cd frontend && BASE_URL="$SITE_URL" npx playwright test --grep "@${state%% *}\\b")
done

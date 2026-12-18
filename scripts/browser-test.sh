#!/usr/bin/env bash
# The browser test: the whole stack in Docker, loaded from saved sansad.in
# responses, with the clock stopped at 18 Dec 2026, 09:00 IST. It uses its own
# Compose project and ports (COMPOSE_PROJECT_NAME, WEB_PORT and API_PORT override
# them), and removes its containers and data when done.
# Photos are not loaded: only a stand-in for one Member's photo is saved.
set -euo pipefail
cd "$(dirname "$0")/.."

export DOGE_FIXED_NOW=2026-12-18T09:00:00+05:30
export WEB_PORT="${WEB_PORT:-3100}" API_PORT="${API_PORT:-8100}"
export SITE_URL="http://localhost:$WEB_PORT"
compose() { docker compose --project-name "${COMPOSE_PROJECT_NAME:-doge-browser-test}" "$@"; }
trap 'compose down --volumes --remove-orphans >/dev/null 2>&1' EXIT

# The calendar, the debate dates of each of its nine Sessions, the Member lists, the
# answers the offices step reads, every Sitting's attendance list, the Bills lists with
# the back covers of the Government Bills' texts, and every Member's list of Questions
# (gzipped).
replays=(--replay /fixtures/session-dates-2026-12-18.json)
for session in 1 2 3 4 5 6 7 8 9; do
  replays+=(--replay "/fixtures/debate-dates-session-$session-2026-12-18.json")
done
for saved in members vacant-constituencies council-of-ministers positions-held speaker deputy-speaker \
  leader-of-opposition attendance bills-lok-sabha bills-rajya-sabha bill-texts; do
  replays+=(--replay "/fixtures/$saved-2026-12-18.json")
done
replays+=(--replay /fixtures/questions-2026-12-19.json.gz)

compose up --detach --build --wait
compose run --rm --no-deps --volume "$PWD/backend/tests/fixtures:/fixtures:ro" \
  api python -m doge.loader sessions members offices attendance bills questions "${replays[@]}"
(cd frontend && BASE_URL="$SITE_URL" npx playwright test)

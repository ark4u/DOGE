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

compose up --detach --build --wait
compose run --rm --no-deps --volume "$PWD/backend/tests/fixtures:/fixtures:ro" \
  api python -m doge.loader calendar members offices \
  --replay /fixtures/session-dates-2026-12-18.json \
  --replay /fixtures/members-2026-12-18.json \
  --replay /fixtures/vacant-constituencies-2026-12-18.json \
  --replay /fixtures/council-of-ministers-2026-12-18.json \
  --replay /fixtures/positions-held-2026-12-18.json \
  --replay /fixtures/speaker-2026-12-18.json \
  --replay /fixtures/deputy-speaker-2026-12-18.json \
  --replay /fixtures/leader-of-opposition-2026-12-18.json
(cd frontend && BASE_URL="$SITE_URL" npx playwright test)

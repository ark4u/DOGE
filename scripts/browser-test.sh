#!/usr/bin/env bash
# The browser test: the whole stack in Docker, loaded from a saved sansad.in
# response, with the clock stopped at 18 Dec 2026, 09:00 IST. It uses its own
# Compose project and ports, and removes its containers and data when done.
set -euo pipefail
cd "$(dirname "$0")/.."

export DOGE_FIXED_NOW=2026-12-18T09:00:00+05:30
export WEB_PORT="${WEB_PORT:-3100}" API_PORT="${API_PORT:-8100}"
export SITE_URL="http://localhost:$WEB_PORT"
compose() { docker compose --project-name doge-browser-test "$@"; }
trap 'compose down --volumes --remove-orphans >/dev/null 2>&1' EXIT

compose up --detach --build --wait
compose run --rm --no-deps --volume "$PWD/backend/tests/fixtures:/fixtures:ro" \
  api python -m doge.loader --replay /fixtures/session-dates-2026-12-18.json
(cd frontend && BASE_URL="$SITE_URL" npx playwright test)

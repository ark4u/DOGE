# DOGE

Indian Parliament tracker: past Sessions, sitting Members, and what is happening while a Session is underway. Its public name is **Open Sabha** (खुली सभा); "DOGE" is the repository's working name and never appears in the site's interface (ADR 0006). The spec is ark4u/DOGE#1 and its tickets; `backend/` (loader and read API) and `frontend/` (Next.js pages) are the bare-bones app from #3 that later tickets grow.

## Checks

- `backend/`: `uv run pytest` (needs Docker: the tests start their own Postgres 16) and `uv run mypy`.
- `frontend/`: `npm run typecheck` and `npm run lint`.
- `scripts/browser-test.sh`: the whole stack in Docker, loaded from saved sansad.in responses with the clock stopped, then the Playwright tests.

## Agent skills

### Issue tracker

Issues and specs live in this repo's GitHub Issues, through the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage roles, each label string equal to its role name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
